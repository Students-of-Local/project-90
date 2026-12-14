#!/usr/bin/env python3
"""Deterministic renderer for the subscription-bill-ledger Project 90 skill.

The <=3B student only transports text: it copies the ledger id, the as-of date, and every
line under BILLS: into one flat JSON card. This script owns every bill rule: splitting the
six pipe-separated fields, reading money and autopay words, normalizing five cadences,
converting each bill to a monthly equivalent and annual total, measuring the days until
the next due date, flagging overdue and manual-pay-soon bills, grouping category totals,
summing the monthly and annual burn, and sorting the upcoming schedule.

Input  (--input): the student's raw JSON card
                  {"ledger_id": "...", "as_of_date": "YYYY-MM-DD", "bill_lines": [...]}.
Output (stdout):  one canonical subscription ledger JSON object, or rule-only FIX: lines
                  with exit 1.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

CARD_KEYS = {"ledger_id", "as_of_date", "bill_lines"}
CENT = Decimal("0.01")
MAX_MONEY = Decimal("1000000000")
ISO_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
MONEY_RE = re.compile(r"^\$?\s*(\d[\d,]*(?:\.\d{1,2})?)$")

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


class CardError(Exception):
    """The card cannot be rendered; the student must re-emit it."""


def _parse_money(text: str, label: str) -> Decimal:
    value = text.strip()
    if not value:
        raise CardError(f"{label} is empty")
    match = MONEY_RE.match(value)
    if match is None:
        raise CardError(f"{label} must be a plain amount such as 19.99")
    try:
        amount = Decimal(match.group(1).replace(",", ""))
    except InvalidOperation as exc:
        raise CardError(f"{label} must be a plain amount such as 19.99") from exc
    if amount <= 0:
        raise CardError(f"{label} must be greater than zero")
    if amount > MAX_MONEY:
        raise CardError(f"{label} is too large")
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def _parse_iso(text: str, label: str) -> datetime.date:
    match = ISO_RE.match(text.strip())
    if match is None:
        raise CardError(f"{label} must be an ISO YYYY-MM-DD date")
    try:
        return datetime.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError as exc:
        raise CardError(f"{label} must be a real calendar date") from exc


def _parse_cycle(text: str) -> str:
    folded = re.sub(r"[\s_-]+", " ", text.strip().lower())
    cycle = CYCLE_ALIASES.get(folded)
    if cycle is None:
        raise CardError("Cycle must be monthly, quarterly, annual, weekly, or biweekly")
    return cycle


def _parse_autopay(text: str) -> bool:
    folded = text.strip().lower()
    if folded in AUTOPAY_TRUE:
        return True
    if folded in AUTOPAY_FALSE:
        return False
    raise CardError("AutoPay must be yes or no")


def _parse_line(line: str, index: int) -> dict[str, object]:
    label = f"bill_lines[{index}]"
    if not line.strip():
        raise CardError(f"{label} is blank; copy only the non-empty BILLS lines")
    parts = [part.strip() for part in line.split("|")]
    if len(parts) != 6:
        raise CardError(f"{label} must have six pipe-separated fields")
    vendor, amount_text, cycle_text, due_text, category, autopay_text = parts
    if not vendor:
        raise CardError(f"{label} vendor is empty")
    if not category:
        raise CardError(f"{label} category is empty")
    if vendor.lower() in {"vendor", "biller", "name"} and "amount" in amount_text.lower():
        raise CardError(f"{label} is a column header; copy only the bill data lines")
    return {
        "vendor": vendor,
        "amount": _parse_money(amount_text, f"{label} amount"),
        "cycle": _parse_cycle(cycle_text),
        "next_due": _parse_iso(due_text, f"{label} NextDue"),
        "category": category,
        "autopay": _parse_autopay(autopay_text),
    }


def _monthly(amount: Decimal, cycle: str) -> Decimal:
    return (amount * MONTHLY_FACTOR[cycle]).quantize(CENT, rounding=ROUND_HALF_UP)


def _annual(amount: Decimal, cycle: str) -> Decimal:
    return (amount * ANNUAL_FACTOR[cycle]).quantize(CENT, rounding=ROUND_HALF_UP)


def _build_bill(source: dict[str, object], as_of: datetime.date) -> dict[str, object]:
    amount = source["amount"]
    cycle = source["cycle"]
    due = source["next_due"]
    assert isinstance(amount, Decimal)
    assert isinstance(cycle, str)
    assert isinstance(due, datetime.date)
    monthly = _monthly(amount, cycle)
    annual = _annual(amount, cycle)
    days = (due - as_of).days
    due_soon = 0 <= days <= 7
    autopay = bool(source["autopay"])
    return {
        "vendor": source["vendor"],
        "amount": float(amount),
        "cycle": cycle,
        "next_due": due.isoformat(),
        "category": source["category"],
        "autopay": autopay,
        "monthly_equivalent": float(monthly),
        "annual_total": float(annual),
        "days_until_due": days,
        "due_within_7_days": due_soon,
        "overdue": days < 0,
        "manual_pay_due_soon": due_soon and not autopay,
    }


def _category_totals(bills: list[dict[str, object]]) -> list[dict[str, object]]:
    groups: dict[str, dict[str, Decimal]] = {}
    for bill in bills:
        category = str(bill["category"])
        if category not in groups:
            groups[category] = {"monthly": Decimal("0.00"), "annual": Decimal("0.00")}
        groups[category]["monthly"] += Decimal(str(bill["monthly_equivalent"]))
        groups[category]["annual"] += Decimal(str(bill["annual_total"]))
    ordered = sorted(groups, key=lambda item: (item.casefold(), item))
    return [
        {
            "category": category,
            "monthly_total": float(groups[category]["monthly"].quantize(CENT, rounding=ROUND_HALF_UP)),
            "annual_total": float(groups[category]["annual"].quantize(CENT, rounding=ROUND_HALF_UP)),
        }
        for category in ordered
    ]


def _upcoming(bills: list[dict[str, object]]) -> list[dict[str, object]]:
    rows = [bill for bill in bills if int(bill["days_until_due"]) >= 0]
    rows.sort(key=lambda bill: (str(bill["next_due"]), str(bill["vendor"]).casefold(), str(bill["vendor"])))
    return [
        {
            "vendor": bill["vendor"],
            "next_due": bill["next_due"],
            "amount": bill["amount"],
            "days_until_due": bill["days_until_due"],
            "manual_pay_due_soon": bill["manual_pay_due_soon"],
        }
        for bill in rows
    ]


def render(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        raise CardError("the card is empty")
    try:
        card = json.loads(text)
    except ValueError as exc:
        raise CardError("the card is not valid JSON") from exc
    if not isinstance(card, dict):
        raise CardError("the card must be one JSON object")
    if set(card) != CARD_KEYS:
        raise CardError("the card must have exactly ledger_id, as_of_date, and bill_lines")
    ledger_id = card["ledger_id"]
    if not isinstance(ledger_id, str) or not ledger_id.strip():
        raise CardError("ledger_id must be a non-empty string")
    as_of_text = card["as_of_date"]
    if not isinstance(as_of_text, str):
        raise CardError("as_of_date must be a string")
    as_of = _parse_iso(as_of_text, "as_of_date")
    raw_lines = card["bill_lines"]
    if not isinstance(raw_lines, list) or not raw_lines:
        raise CardError("bill_lines must be a non-empty array of strings")
    if not all(isinstance(line, str) for line in raw_lines):
        raise CardError("bill_lines must hold only strings")
    sources = [_parse_line(line, index) for index, line in enumerate(raw_lines)]
    bills = [_build_bill(source, as_of) for source in sources]
    total_monthly = sum((Decimal(str(bill["monthly_equivalent"])) for bill in bills), Decimal("0.00"))
    total_annual = sum((Decimal(str(bill["annual_total"])) for bill in bills), Decimal("0.00"))
    payload = {
        "ledger_id": ledger_id.strip(),
        "as_of_date": as_of.isoformat(),
        "bill_count": len(bills),
        "bills": bills,
        "category_totals": _category_totals(bills),
        "total_monthly_burn": float(total_monthly.quantize(CENT, rounding=ROUND_HALF_UP)),
        "total_annual_burn": float(total_annual.quantize(CENT, rounding=ROUND_HALF_UP)),
        "upcoming_bills": _upcoming(bills),
    }
    return json.dumps(payload, ensure_ascii=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args(argv)
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
    except OSError:
        print("FIX: Could not read the card file. Output the card as one file.")
        return 1
    try:
        print(render(raw))
    except CardError as exc:
        print(f"FIX: {exc}. Output one JSON object with ledger_id, as_of_date, and bill_lines.")
        return 1
    except Exception:  # noqa: BLE001 - any unforeseen input still gets a FIX line, never a traceback
        print("FIX: The card could not be rendered. Output one JSON object with ledger_id, as_of_date, and bill_lines.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
