#!/usr/bin/env python3
"""Deterministic two-layer checker for the accounting-journal-entry Project 90 skill.

Layer 1 (`runtime`): inspects ONLY the case input and the rendered journal entry. It
  validates the canonical shape, re-adds both sides with Decimal, proves the entry
  balances, requires debit lines first and each side in account order, and rejects an
  amount that is not written in the transaction description. Diagnostics never name an
  expected account, amount or date: they name the rule that failed.
Layer 2 (`grade`):   runs Layer 1 plus an exact comparison of entry_date, every line's
  account, side and cents amount, both totals, and the balanced flag against `expected`.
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

TOP_KEYS = {"entry_date", "memo", "lines", "total_debits", "total_credits", "balanced"}
LINE_KEYS = {"account", "side", "amount"}
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
CENT = Decimal("0.01")

ACCOUNTS: tuple[str, ...] = (
    "1000 Cash",
    "1010 Accounts Receivable",
    "1100 Inventory",
    "1200 Prepaid Insurance",
    "1400 Equipment",
    "1450 Accumulated Depreciation - Equipment",
    "2000 Accounts Payable",
    "2100 Sales Tax Payable",
    "2200 Accrued Payroll",
    "2210 Payroll Taxes Payable",
    "2300 Deferred Revenue",
    "2400 Notes Payable",
    "3000 Owner's Equity",
    "4000 Sales Revenue",
    "4100 Service Revenue",
    "4900 Sales Returns and Allowances",
    "5000 Cost of Goods Sold",
    "5100 Rent Expense",
    "5200 Utilities Expense",
    "5300 Supplies Expense",
    "5400 Salaries Expense",
    "5500 Depreciation Expense",
    "5600 Interest Expense",
    "5700 Insurance Expense",
)
ACCOUNT_INDEX = {account: idx for idx, account in enumerate(ACCOUNTS)}


def _to_cents(value: Any) -> int | None:
    """Exact positive cents for cent-exact JSON text or a number, else None."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    text = str(value).strip()
    if not text or not re.fullmatch(r"\d+(?:\.\d+)?", text):
        return None
    try:
        dec = Decimal(text)
    except InvalidOperation:
        return None
    if not dec.is_finite() or dec <= 0 or dec != dec.quantize(CENT):
        return None
    return int((dec * 100).to_integral_value())


def _fmt(cents: int) -> str:
    return f"{Decimal(cents) / 100:.2f}"


KEY_LABELS = {"total_debits": "DR total field", "total_credits": "CR total field"}


def _key_names(keys: list[str]) -> str:
    return ", ".join(KEY_LABELS.get(key, key) for key in keys)


def _input_cents(input_text: str) -> set[int]:
    """Every cent amount written anywhere in the description, exact and lossless."""
    found: set[int] = set()
    for match in NUMBER_RE.finditer(input_text):
        token = match.group(0).replace(",", "").rstrip(".")
        if not token or not re.fullmatch(r"\d+(?:\.\d+)?", token):
            continue
        try:
            dec = Decimal(token)
        except InvalidOperation:
            continue
        if dec.is_finite() and dec > 0 and dec == dec.quantize(CENT):
            found.add(int((dec * 100).to_integral_value()))
    return found


def _parse_json(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. The renderer must print the journal entry JSON object."
        ]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences. Output only the journal entry JSON object."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be one JSON object starting with { and ending with }."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: The top-level JSON value must be an object."]
    return data, []


def check_runtime(input_text: str, output: str) -> list[str]:
    data, fixes = _parse_json(output)
    if data is None:
        return fixes

    missing = sorted(TOP_KEYS - set(data))
    extra = sorted(set(data) - TOP_KEYS)
    if missing:
        fixes.append(f"FIX: Add the missing key(s): {_key_names(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove the unexpected key(s): {_key_names(extra)}.")
    if fixes:
        return fixes

    entry_date = data["entry_date"]
    if not isinstance(entry_date, str) or not ISO_DATE_RE.fullmatch(entry_date):
        fixes.append(
            "FIX: `entry_date` must be an ISO calendar date in year-month-day form."
        )
    else:
        try:
            date(int(entry_date[0:4]), int(entry_date[5:7]), int(entry_date[8:10]))
        except ValueError:
            fixes.append(
                "FIX: `entry_date` must be a real calendar date in year-month-day form."
            )

    memo = data["memo"]
    if not isinstance(memo, str) or not memo.strip() or len(memo) > 200:
        fixes.append("FIX: `memo` must be one short non-empty line of text.")

    lines = data["lines"]
    if not isinstance(lines, list):
        fixes.append("FIX: `lines` must be a JSON array of journal lines.")
        return fixes
    if len(lines) < 2:
        fixes.append("FIX: `lines` must hold at least two lines, one on each side.")
    if len(lines) > 12:
        fixes.append("FIX: `lines` holds too many lines for one transaction.")

    parsed: list[tuple[str, str, int]] = []
    for index, item in enumerate(lines, start=1):
        label = f"lines[{index}]"
        if not isinstance(item, dict) or set(item) != LINE_KEYS:
            fixes.append(
                f"FIX: `{label}` must have exactly the keys account, side and amount."
            )
            continue
        account = item["account"]
        if not isinstance(account, str) or account not in ACCOUNT_INDEX:
            fixes.append(
                f"FIX: `{label}.account` must be one exact chart-of-accounts string from the skill table."
            )
            continue
        side = item["side"]
        if side not in {"debit", "credit"}:
            fixes.append(
                f"FIX: `{label}.side` must be the lowercase side word from the card schema."
            )
            continue
        cents = _to_cents(item["amount"])
        if cents is None:
            fixes.append(
                f"FIX: `{label}.amount` must be a positive cent-exact amount written as text."
            )
            continue
        parsed.append((account, side, cents))

    if fixes:
        return fixes

    seen: set[tuple[str, str]] = set()
    for account, side, _cents in parsed:
        if (account, side) in seen:
            fixes.append(
                f"FIX: One account appears twice on the same side. Keep one line per account and side."
            )
        seen.add((account, side))

    ranks = [0 if side == "debit" else 1 for _account, side, _cents in parsed]
    if ranks != sorted(ranks):
        fixes.append("FIX: Order `lines` with all DR lines first, then all CR lines.")
    for block in ("debit", "credit"):
        accounts = [ACCOUNT_INDEX[a] for a, side, _c in parsed if side == block]
        if accounts != sorted(accounts):
            fixes.append(
                "FIX: Within each side, order `lines` by chart-of-accounts code, lowest first."
            )

    total_debits = sum(cents for _a, side, cents in parsed if side == "debit")
    total_credits = sum(cents for _a, side, cents in parsed if side == "credit")
    declared_debits = _to_cents(data["total_debits"])
    declared_credits = _to_cents(data["total_credits"])
    if declared_debits is None or declared_credits is None:
        fixes.append(
            "FIX: The DR total field and the CR total field must be positive cent-exact amounts written as text."
        )
    else:
        if declared_debits != total_debits:
            fixes.append(
                "FIX: The DR total field must equal the exact sum of the DR lines."
            )
        if declared_credits != total_credits:
            fixes.append(
                "FIX: The CR total field must equal the exact sum of the CR lines."
            )

    balanced = data["balanced"]
    if not isinstance(balanced, bool):
        fixes.append("FIX: `balanced` must be a JSON boolean.")
    elif total_debits != total_credits:
        fixes.append(
            "FIX: A journal entry must balance; the DR total and the CR total must be equal."
        )
    elif balanced is not True:
        fixes.append("FIX: This entry balances, so `balanced` must be true.")

    stated = _input_cents(input_text)
    for index, (_account, _side, cents) in enumerate(parsed, start=1):
        if cents not in stated:
            fixes.append(
                f"FIX: `lines[{index}].amount` is not an amount written in the transaction description. "
                "Copy every amount exactly as the description writes it."
            )
    return fixes


def _diff_expected(data: dict[str, Any], expected: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if data.get("entry_date") != expected.get("entry_date"):
        errors.append(
            f"FAIL: entry_date={data.get('entry_date')!r} expected {expected.get('entry_date')!r}"
        )

    got = [
        (item.get("account"), item.get("side"), _to_cents(item.get("amount")))
        for item in data.get("lines", [])
        if isinstance(item, dict)
    ]
    want = [
        (item.get("account"), item.get("side"), _to_cents(item.get("amount")))
        for item in expected.get("lines", [])
        if isinstance(item, dict)
    ]
    if got != want:
        errors.append(f"FAIL: lines={got!r} expected {want!r}")

    for field in ("total_debits", "total_credits"):
        if _to_cents(data.get(field)) != _to_cents(expected.get(field)):
            errors.append(
                f"FAIL: {field}={data.get(field)!r} expected {expected.get(field)!r}"
            )

    if data.get("balanced") is not expected.get("balanced"):
        errors.append(
            f"FAIL: balanced={data.get('balanced')!r} expected {expected.get('balanced')!r}"
        )
    return errors


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors
    data = json.loads(output.strip())
    errors.extend(_diff_expected(data, case["expected"]))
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
