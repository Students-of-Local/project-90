#!/usr/bin/env python3
"""Deterministic renderer for schedule-sla-calc.

Pure function of --input ONLY. A <=3B student model reads a contract, vendor email, SLA
ticket, or project notice and emits one bounded JSON card (anchor_date, operation, amount,
holidays, count, label). This script owns ALL calendar arithmetic: exact day offsets,
business-day stepping that skips weekends plus an explicit holiday list, month-end clamped
month shifts, and repeated/milestone schedules. The model never does calendar math.
"""

from __future__ import annotations

import argparse
import calendar
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

REQUIRED_KEYS = ("anchor_date", "operation", "amount", "holidays", "count", "label")
ALLOWED_KEYS = set(REQUIRED_KEYS)

ADD_DAYS = "add_days"
SUB_DAYS = "sub_days"
ADD_BUSINESS = "add_business_days"
SUB_BUSINESS = "sub_business_days"
ADD_MONTHS = "add_months"
RECURRING = "recurring_dates"

OPERATION_HINTS = "add_days, sub_days, add_business_days, sub_business_days, add_months, recurring_dates"

OP_ALIASES = {
    "add_days": ADD_DAYS,
    "ad_days": ADD_DAYS,
    "add_day": ADD_DAYS,
    "adddays": ADD_DAYS,
    "plus_days": ADD_DAYS,
    "sub_days": SUB_DAYS,
    "subtract_days": SUB_DAYS,
    "minus_days": SUB_DAYS,
    "sub_day": SUB_DAYS,
    "subdays": SUB_DAYS,
    "add_business_days": ADD_BUSINESS,
    "add_business_day": ADD_BUSINESS,
    "addbusinessdays": ADD_BUSINESS,
    "business_days_add": ADD_BUSINESS,
    "add_work_days": ADD_BUSINESS,
    "sub_business_days": SUB_BUSINESS,
    "sub_business_day": SUB_BUSINESS,
    "subbusinessdays": SUB_BUSINESS,
    "business_days_sub": SUB_BUSINESS,
    "subtract_business_days": SUB_BUSINESS,
    "add_months": ADD_MONTHS,
    "add_month": ADD_MONTHS,
    "addmonths": ADD_MONTHS,
    "plus_months": ADD_MONTHS,
    "recurring_dates": RECURRING,
    "recurring": RECURRING,
    "recurrence": RECURRING,
    "repeat_dates": RECURRING,
    "recurring_date": RECURRING,
}

SCHEDULE_PARTS = {
    ADD_DAYS: ("add", "days"),
    SUB_DAYS: ("subtract", "days"),
    ADD_BUSINESS: ("add", "business days"),
    SUB_BUSINESS: ("subtract", "business days"),
    ADD_MONTHS: ("add", "months"),
}

WEEKDAY_NAMES = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)

ISO_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
LOOSE_DATE_RE = re.compile(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})$")
DATETIME_PREFIX_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})[T ]\d{2}:\d{2}")
DIGITS_RE = re.compile(r"^[+]?(\d+)(?:\.0+)?$")

MAX_DAY_AMOUNT = 36500
MAX_BUSINESS_AMOUNT = 2000
MAX_MONTH_AMOUNT = 600
MAX_COUNT = 240
MAX_HOLIDAYS = 90
MAX_LABEL_CHARS = 60


def _parse_iso_date(raw: Any, field: str) -> tuple[date | None, str | None]:
    """Accept strict ISO dates plus YYYY/MM/DD, YYYY.MM.DD, and ISO datetimes."""
    if not isinstance(raw, str):
        return None, f"FIX: {field} must be a string date like 2027-03-31."
    text = raw.strip().strip('"').strip("'").strip()
    m = (
        ISO_DATE_RE.match(text)
        or LOOSE_DATE_RE.match(text)
        or DATETIME_PREFIX_RE.match(text)
    )
    if not m:
        return (
            None,
            f"FIX: {field} {raw!r} is not ISO YYYY-MM-DD. Copy the exact calendar date from the notice.",
        )
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3))), None
    except ValueError:
        return (
            None,
            f"FIX: {field} {raw!r} is not a real calendar date. Copy the exact calendar date from the notice.",
        )


def _parse_count_value(raw: Any, field: str) -> tuple[int | None, str | None]:
    """Accept integers, integral floats, and plain digit strings."""
    if isinstance(raw, bool):
        return None, f"FIX: {field} must be a whole number, got {raw!r}."
    if isinstance(raw, int):
        return raw, None
    if isinstance(raw, float):
        if raw != raw or raw in (float("inf"), float("-inf")) or raw != int(raw):
            return None, f"FIX: {field} must be a whole number, got {raw!r}."
        return int(raw), None
    if isinstance(raw, str):
        m = DIGITS_RE.match(raw.strip())
        if m:
            return int(m.group(1)), None
    return None, f"FIX: {field} must be a whole number, got {raw!r}."


def _normalize_operation(raw: Any) -> tuple[str | None, str | None]:
    if not isinstance(raw, str):
        return None, f"FIX: operation must be a string. Use one of: {OPERATION_HINTS}."
    key = raw.strip().lower()
    key = re.sub(r"[\s\-]+", "_", key)
    key = re.sub(r"[^a-z0-9_]+", "", key)
    op = OP_ALIASES.get(key)
    if op is None:
        return (
            None,
            f"FIX: operation {raw!r} is not allowed. Use exactly one of: {OPERATION_HINTS}.",
        )
    return op, None


def _normalize_holidays(raw: Any) -> tuple[list[date] | None, list[str]]:
    fixes: list[str] = []
    if raw is None:
        return [], fixes
    if not isinstance(raw, list):
        return None, [
            "FIX: holidays must be a JSON list of ISO dates. Use [] when the notice lists no closures."
        ]
    if len(raw) > MAX_HOLIDAYS:
        return None, [
            f"FIX: holidays has {len(raw)} entries (max {MAX_HOLIDAYS}). List only the dates the notice names."
        ]
    seen: list[date] = []
    for item in raw:
        day, err = _parse_iso_date(item, "each holidays entry")
        if err or day is None:
            return None, [
                err or "FIX: holidays must contain ISO YYYY-MM-DD dates only."
            ]
        if day not in seen:
            seen.append(day)
    seen.sort()
    return seen, fixes


def _normalize_label(raw: Any) -> tuple[str | None, str | None]:
    if not isinstance(raw, str):
        return (
            None,
            "FIX: label must be a string copied from the notice reference such as SLA-4471 or CTR-2027-014.",
        )
    text = raw.strip()
    for wrapper in ('"', "'", "`"):
        if len(text) >= 2 and text.startswith(wrapper) and text.endswith(wrapper):
            text = text[1:-1].strip()
    text = re.sub(r"[*_]+", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return (
            None,
            "FIX: label must be the reference code printed in the notice, such as SLA-4471.",
        )
    if len(text) > MAX_LABEL_CHARS:
        return (
            None,
            f"FIX: label is {len(text)} characters (max {MAX_LABEL_CHARS}). Copy only the short reference code.",
        )
    return text, None


def _clamp_month(anchor: date, months: int) -> date:
    """Shift whole months and clamp the day to the target month's last day."""
    total = (anchor.year * 12 + (anchor.month - 1)) + months
    year, month = divmod(total, 12)
    month += 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(anchor.day, last_day))


def _is_business_day(day: date, holidays: set[date]) -> bool:
    return day.weekday() < 5 and day not in holidays


def _step_business_days(
    anchor: date, amount: int, holidays: set[date], direction: int
) -> date:
    step = timedelta(days=direction)
    cursor = anchor
    counted = 0
    while counted < amount:
        cursor = cursor + step
        if _is_business_day(cursor, holidays):
            counted += 1
    return cursor


def _unit_text(unit: str, amount: int) -> str:
    """Canonical singular/plural phrasing so the artifact reads like English."""
    if amount == 1 and unit.endswith("s"):
        return unit[:-1]
    return unit


def _schedule_text(operation: str, amount: int, count: int) -> str:
    if operation == RECURRING:
        return f"every {amount} {_unit_text('days', amount)} x{count}"
    verb, unit = SCHEDULE_PARTS[operation]
    return f"{verb} {amount} {_unit_text(unit, amount)}"


def _compute_result(
    operation: str,
    anchor: date,
    amount: int,
    holidays: list[date],
    count: int,
) -> date:
    holiday_set = set(holidays)
    if operation == ADD_DAYS:
        return anchor + timedelta(days=amount)
    if operation == SUB_DAYS:
        return anchor - timedelta(days=amount)
    if operation == ADD_BUSINESS:
        return _step_business_days(anchor, amount, holiday_set, 1)
    if operation == SUB_BUSINESS:
        return _step_business_days(anchor, amount, holiday_set, -1)
    if operation == ADD_MONTHS:
        return _clamp_month(anchor, amount)
    return anchor + timedelta(days=amount * count)


def render_schedule_json(raw_text: str) -> tuple[str | None, list[str]]:
    raw = raw_text.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with keys: "
            "anchor_date, operation, amount, holidays, count, label."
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
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object."]

    keys = set(data.keys())
    missing = [key for key in REQUIRED_KEYS if key not in keys]
    extra = sorted(keys - ALLOWED_KEYS)
    if missing:
        return None, [f"FIX: Missing required JSON keys: {', '.join(missing)}."]
    if extra:
        return None, [f"FIX: Remove unexpected JSON keys: {', '.join(extra)}."]

    fixes: list[str] = []

    anchor, err = _parse_iso_date(data["anchor_date"], "anchor_date")
    if err:
        fixes.append(err)

    operation, err = _normalize_operation(data["operation"])
    if err:
        fixes.append(err)

    amount, err = _parse_count_value(data["amount"], "amount")
    if err:
        fixes.append(err)
    elif amount < 0:
        fixes.append("FIX: amount must be zero or a positive whole number.")
        amount = None
    elif operation in (ADD_DAYS, SUB_DAYS) and amount > MAX_DAY_AMOUNT:
        fixes.append(
            f"FIX: amount is too large for day arithmetic (max {MAX_DAY_AMOUNT})."
        )
        amount = None
    elif operation in (ADD_BUSINESS, SUB_BUSINESS) and amount > MAX_BUSINESS_AMOUNT:
        fixes.append(
            f"FIX: amount is too large for business-day arithmetic (max {MAX_BUSINESS_AMOUNT})."
        )
        amount = None
    elif operation == ADD_MONTHS and amount > MAX_MONTH_AMOUNT:
        fixes.append(
            f"FIX: amount is too large for month arithmetic (max {MAX_MONTH_AMOUNT})."
        )
        amount = None

    holidays, holiday_fixes = _normalize_holidays(data["holidays"])
    fixes.extend(holiday_fixes)

    count, err = _parse_count_value(data["count"], "count")
    if err:
        fixes.append(err)
    elif count < 0:
        fixes.append("FIX: count must be zero or a positive whole number.")
        count = None
    elif count > MAX_COUNT:
        fixes.append(f"FIX: count is too large (max {MAX_COUNT}).")
        count = None

    label, err = _normalize_label(data["label"])
    if err:
        fixes.append(err)

    if operation == RECURRING:
        if amount is not None and amount < 1:
            fixes.append(
                "FIX: recurring_dates needs amount >= 1 (the day interval between occurrences)."
            )
        if count is not None and count < 1:
            fixes.append(
                "FIX: recurring_dates needs count >= 1 (how many occurrences the notice names)."
            )

    if (
        fixes
        or anchor is None
        or operation is None
        or amount is None
        or holidays is None
        or count is None
        or label is None
    ):
        return None, fixes

    result = _compute_result(operation, anchor, amount, holidays, count)
    rendered = {
        "label": label,
        "anchor_date": anchor.isoformat(),
        "result_date": result.isoformat(),
        "schedule": _schedule_text(operation, amount, count),
        "day_of_week": WEEKDAY_NAMES[result.weekday()],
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
    rendered, fixes = render_schedule_json(raw)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
