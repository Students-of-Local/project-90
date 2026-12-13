#!/usr/bin/env python3
"""Deterministic renderer for the accounting-journal-entry Project 90 skill.

The <=3B student reads one realistic transaction description and emits one bounded
JSON card (entry_date, memo, lines).  This script does every mechanical step that a
small model gets wrong: it parses amounts to exact cents with Decimal, computes both
totals, proves total_debits == total_credits, refuses an unbalanced entry with a FIX
line, sorts the lines (debits first, then credits, each by account code), and prints
the canonical journal entry.

It never reads the eval case and never guesses a line the student did not supply.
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

CARD_KEYS = {"entry_date", "memo", "lines"}
LINE_KEYS = {"account", "side", "amount"}
CENT = Decimal("0.01")

# Chart of accounts: the only account strings a journal line may use.
ACCOUNTS: tuple[tuple[str, str], ...] = (
    ("1000", "Cash"),
    ("1010", "Accounts Receivable"),
    ("1100", "Inventory"),
    ("1200", "Prepaid Insurance"),
    ("1400", "Equipment"),
    ("1450", "Accumulated Depreciation - Equipment"),
    ("2000", "Accounts Payable"),
    ("2100", "Sales Tax Payable"),
    ("2200", "Accrued Payroll"),
    ("2210", "Payroll Taxes Payable"),
    ("2300", "Deferred Revenue"),
    ("2400", "Notes Payable"),
    ("3000", "Owner's Equity"),
    ("4000", "Sales Revenue"),
    ("4100", "Service Revenue"),
    ("4900", "Sales Returns and Allowances"),
    ("5000", "Cost of Goods Sold"),
    ("5100", "Rent Expense"),
    ("5200", "Utilities Expense"),
    ("5300", "Supplies Expense"),
    ("5400", "Salaries Expense"),
    ("5500", "Depreciation Expense"),
    ("5600", "Interest Expense"),
    ("5700", "Insurance Expense"),
)
CANONICAL = tuple(f"{code} {name}" for code, name in ACCOUNTS)
MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "sept": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}
CURRENCY_WORD_RE = re.compile(r"(?i)\b(?:usd|eur|gbp|cad|aud)\b")


def _alias(text: str) -> str:
    folded = text.strip().lower().replace("&", " and ")
    folded = re.sub(r"[^a-z0-9]+", " ", folded)
    return " ".join(folded.split())


ACCOUNT_LOOKUP: dict[str, str] = {}
for _code, _name in ACCOUNTS:
    _canonical = f"{_code} {_name}"
    for _alias_text in (_canonical, _code, _name, _name.replace(" - ", " ")):
        ACCOUNT_LOOKUP.setdefault(_alias(_alias_text), _canonical)


def _parse_amount(raw: Any) -> tuple[int | None, str]:
    """Return (cents, "") or (None, reason). Rejects negatives, zero and sub-cent values."""
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        return None, "must be a number or numeric text"
    text = str(raw).strip()
    if not text:
        return None, "is empty"
    negative = text.startswith("(") and text.endswith(")")
    if negative:
        text = text[1:-1]
    for symbol in ("$", "\u20ac", "\u00a3", "\u00a5", "\u00a0", ","):
        text = text.replace(symbol, "")
    text = CURRENCY_WORD_RE.sub("", text)
    text = text.replace("\u2212", "-").replace(" ", "").rstrip(".")
    if text.startswith("+"):
        text = text[1:]
    if negative or text.startswith("-"):
        return None, "must be positive (choose the side instead of a negative amount)"
    if not re.fullmatch(r"\d+(?:\.\d+)?", text):
        return None, "is not a plain number"
    try:
        dec = Decimal(text)
    except InvalidOperation:
        return None, "is not a plain number"
    if not dec.is_finite() or dec <= 0:
        return None, "must be greater than zero"
    if dec != dec.quantize(CENT):
        return None, "must be exact to the cent (at most two decimal places)"
    return int((dec * 100).to_integral_value()), ""


def _parse_date(raw: Any) -> str | None:
    if not isinstance(raw, str):
        return None
    text = " ".join(raw.strip().rstrip(".").replace(",", " ").split()).lower()
    if not text:
        return None
    text = re.sub(r"(\d+)(?:st|nd|rd|th)\b", r"\1", text)

    m = re.fullmatch(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", text)
    if m:
        year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        m = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", text)
        if m:
            month, day, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        else:
            m = re.fullmatch(r"([a-z]+) (\d{1,2}) (\d{4})", text)
            if m and m.group(1) in MONTHS:
                month, day, year = MONTHS[m.group(1)], int(m.group(2)), int(m.group(3))
            else:
                m = re.fullmatch(r"(\d{1,2}) ([a-z]+) (\d{4})", text)
                if not (m and m.group(2) in MONTHS):
                    return None
                day, month, year = int(m.group(1)), MONTHS[m.group(2)], int(m.group(3))
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def _fmt(cents: int) -> str:
    return f"{Decimal(cents) / 100:.2f}"


def _accounts_hint() -> str:
    return "; ".join(CANONICAL)


def render_card(raw_text: str) -> tuple[dict[str, Any] | None, list[str], int | None]:
    """Render the student card. Returns (canonical entry, FIX lines, index of the unbalanced line)."""
    raw = raw_text.strip()
    if not raw:
        return (
            None,
            [
                "FIX: Output is empty. Output one raw JSON card with keys entry_date, memo, lines."
            ],
            None,
        )
    if "```" in raw:
        return (
            None,
            ["FIX: Remove markdown code fences. Output ONLY the raw JSON card."],
            None,
        )
    if not (raw.startswith("{") and raw.endswith("}")):
        return (
            None,
            ["FIX: Output must be one JSON object starting with { and ending with }."],
            None,
        )
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return (
            None,
            [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."],
            None,
        )
    if not isinstance(data, dict):
        return None, ["FIX: The top-level JSON value must be an object."], None

    missing = sorted(CARD_KEYS - set(data))
    extra = sorted(set(data) - CARD_KEYS)
    if missing:
        return (
            None,
            [
                f"FIX: Add the missing key(s): {', '.join(missing)}. The card has exactly entry_date, memo, lines."
            ],
            None,
        )
    if extra:
        return (
            None,
            [
                f"FIX: Remove the unexpected key(s): {', '.join(extra)}. The card has exactly entry_date, memo, lines."
            ],
            None,
        )

    entry_date = _parse_date(data["entry_date"])
    if entry_date is None:
        return (
            None,
            [
                "FIX: `entry_date` must be the transaction date. Copy the date written in the description, "
                "for example 2026-03-14 or March 14, 2026."
            ],
            None,
        )

    memo = data["memo"]
    if not isinstance(memo, str) or not memo.strip():
        return (
            None,
            ["FIX: `memo` must be one short line naming the transaction."],
            None,
        )
    memo = " ".join(memo.split())[:200]

    lines = data["lines"]
    if not isinstance(lines, list):
        return None, ["FIX: `lines` must be a JSON array of journal lines."], None
    if len(lines) < 2:
        return (
            None,
            [
                "FIX: `lines` must hold at least two lines, so total debits can equal total credits."
            ],
            None,
        )
    if len(lines) > 12:
        return (
            None,
            [
                "FIX: `lines` holds too many lines. Every supported transaction needs at most five lines."
            ],
            None,
        )

    normalized: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    fixes: list[str] = []
    for index, item in enumerate(lines, start=1):
        label = f"lines[{index}]"
        if not isinstance(item, dict):
            fixes.append(
                f"FIX: `{label}` must be an object with account, side and amount."
            )
            continue
        if set(item) != LINE_KEYS:
            fixes.append(
                f"FIX: `{label}` must have exactly the keys account, side, amount."
            )
            continue
        account_raw = item["account"]
        if not isinstance(account_raw, str) or not account_raw.strip():
            fixes.append(
                f"FIX: `{label}.account` must be an account name from the chart of accounts."
            )
            continue
        account = ACCOUNT_LOOKUP.get(_alias(account_raw))
        if account is None:
            fixes.append(
                f"FIX: `{label}.account` = {account_raw.strip()!r} is not in the chart of accounts. "
                f"Use one exact account string: {_accounts_hint()}."
            )
            continue
        side_raw = item["side"]
        side_text = side_raw.strip().lower() if isinstance(side_raw, str) else ""
        if side_text in {"debit", "dr", "deb", "d", "debits"}:
            side = "debit"
        elif side_text in {"credit", "cr", "cred", "c", "credits"}:
            side = "credit"
        else:
            fixes.append(f"FIX: `{label}.side` must be debit or credit.")
            continue
        cents, reason = _parse_amount(item["amount"])
        if cents is None:
            fixes.append(
                f"FIX: `{label}.amount` = {item['amount']!r} {reason}. Write a positive amount such as 1250.00."
            )
            continue
        if (account, side) in seen:
            fixes.append(
                f"FIX: {account} appears twice on the {side} side. Keep one line per account and side."
            )
            continue
        seen.add((account, side))
        normalized.append({"account": account, "side": side, "cents": cents})

    if fixes:
        return None, fixes, None

    total_debits = sum(line["cents"] for line in normalized if line["side"] == "debit")
    total_credits = sum(
        line["cents"] for line in normalized if line["side"] == "credit"
    )
    if total_debits != total_credits:
        diff = abs(total_debits - total_credits)
        short = "credit" if total_debits > total_credits else "debit"
        return (
            None,
            [
                f"FIX: The entry does not balance. Total debits {_fmt(total_debits)} vs total credits "
                f"{_fmt(total_credits)}; the difference is {_fmt(diff)}. Add or correct a {short} line for "
                f"{_fmt(diff)} so both totals match."
            ],
            None,
        )

    normalized.sort(
        key=lambda line: (
            0 if line["side"] == "debit" else 1,
            line["account"],
            line["cents"],
        )
    )
    entry = {
        "entry_date": entry_date,
        "memo": memo,
        "lines": [
            {
                "account": line["account"],
                "side": line["side"],
                "amount": _fmt(line["cents"]),
            }
            for line in normalized
        ],
        "total_debits": _fmt(total_debits),
        "total_credits": _fmt(total_credits),
        "balanced": True,
    }
    return entry, [], None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8")
    entry, fixes, _unbalanced = render_card(raw)
    if entry is None:
        for line in fixes:
            print(line)
        return 1
    print(json.dumps(entry, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
