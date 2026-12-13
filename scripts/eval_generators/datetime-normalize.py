#!/usr/bin/env python3
"""Deterministic eval-case generator for the datetime-normalize Project 90 skill.

Each record carries its own (TZ, optional NOW, optional FORMAT, TEXT). The expected RFC 3339
timestamp is computed here from that record with Python's zoneinfo database, applying the task
rules directly (gap -> post-transition offset, fold -> first/DST occurrence). The skill is never
executed, imported, or consulted. stdlib only, no network, no subprocess.

Usage:
    python3 scripts/eval_generators/datetime-normalize.py --split dev --out skills/datetime-normalize/evals/dev.jsonl
"""

from __future__ import annotations

import argparse
import calendar
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

WEEKDAYS = {
    "monday": 0,
    "mon": 0,
    "tuesday": 1,
    "tue": 1,
    "tues": 1,
    "wednesday": 2,
    "wed": 2,
    "thursday": 3,
    "thu": 3,
    "thur": 3,
    "thurs": 3,
    "friday": 4,
    "fri": 4,
    "saturday": 5,
    "sat": 5,
    "sunday": 6,
    "sun": 6,
}

MONTHS = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}

ABBREVIATION_MINUTES = {
    "EST": -5 * 60,
    "EDT": -4 * 60,
    "CST": -6 * 60,
    "CDT": -5 * 60,
    "MST": -7 * 60,
    "MDT": -6 * 60,
    "PST": -8 * 60,
    "PDT": -7 * 60,
    "GMT": 0,
    "UTC": 0,
}

_MONTH_RE = "(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + ")"
_WEEKDAY_RE = "(" + "|".join(sorted(WEEKDAYS, key=len, reverse=True)) + ")"

TIME_12_RE = re.compile(r"(?<!\d)(\d{1,2})(?::(\d{2}))?\s*([ap])\.?\s*m\.?", re.I)
TIME_24_RE = re.compile(r"(?<!\d)(\d{1,2}):(\d{2})(?::(\d{2}))?(?!\d)")
DATE_ISO_RE = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
DATE_SLASH_RE = re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)")
DATE_MONTH_FIRST_RE = re.compile(
    r"\b" + _MONTH_RE + r"\s+(\d{1,2})(?:st|nd|rd|th)?\s*,?\s*(\d{4})\b", re.I
)
DATE_MONTH_FIRST_NO_YEAR_RE = re.compile(
    r"\b" + _MONTH_RE + r"\s+(\d{1,2})(?:st|nd|rd|th)?\b(?!\s*,?\s*\d{4})", re.I
)
DATE_DAY_FIRST_RE = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+" + _MONTH_RE + r"\s*,?\s*(\d{4})\b", re.I
)
RELATIVE_RE = re.compile(r"\b(?:(next|this|coming)\s+)?" + _WEEKDAY_RE + r"\b", re.I)
DAY_WORD_RE = re.compile(r"\b(today|tomorrow)\b", re.I)
ABBREV_RE = re.compile(r"\b(EST|EDT|CST|CDT|MST|MDT|PST|PDT|GMT|UTC)\b", re.I)
ISO_Z_RE = re.compile(r"\d{2}:\d{2}(?::\d{2})?Z\b")


def _parse_now(raw: str) -> datetime:
    parts = raw.split(None, 1)
    if len(parts) == 2 and parts[0].lower() in WEEKDAYS and parts[1][:1].isdigit():
        stamp = datetime.fromisoformat(parts[1])
        if stamp.strftime("%a").lower() != parts[0][:3].lower():
            raise ValueError(f"NOW weekday {parts[0]!r} does not match {stamp.date()}")
        return stamp
    return datetime.fromisoformat(raw)


def _clock(text: str) -> tuple[int, int]:
    m = TIME_12_RE.search(text)
    if m:
        hour = int(m.group(1))
        minute = int(m.group(2) or 0)
        if not 1 <= hour <= 12 or minute > 59:
            raise ValueError(f"bad 12h time in {text!r}")
        if hour == 12:
            hour = 0
        if m.group(3).lower() == "p":
            hour += 12
        return hour, minute
    m = TIME_24_RE.search(text)
    if m:
        hour, minute = int(m.group(1)), int(m.group(2))
        if hour > 23 or minute > 59:
            raise ValueError(f"bad 24h time in {text!r}")
        return hour, minute
    if re.search(r"\bnoon\b", text, re.I):
        return 12, 0
    if re.search(r"\bmidnight\b", text, re.I):
        return 0, 0
    raise ValueError(f"no clock time in {text!r}")


def _calendar_date(
    text: str, now: datetime | None, fmt: str | None
) -> tuple[int, int, int] | None:
    m = DATE_ISO_RE.search(text)
    if m:
        return int(m.group(1)), int(m.group(2)), int(m.group(3))

    m = DATE_MONTH_FIRST_RE.search(text)
    if m:
        return int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2))

    m = DATE_DAY_FIRST_RE.search(text)
    if m:
        return int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1))

    m = DATE_MONTH_FIRST_NO_YEAR_RE.search(text)
    if m:
        if now is None:
            raise ValueError(f"month-name date without a year needs NOW in {text!r}")
        return now.year, MONTHS[m.group(1).lower()], int(m.group(2))

    m = DATE_SLASH_RE.search(text)
    if m:
        first, second, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        order = (fmt or "MM/DD/YYYY").strip().upper()
        if order.startswith("DD"):
            day, month = first, second
        elif order.startswith("MM"):
            month, day = first, second
        else:
            raise ValueError(f"unsupported FORMAT {fmt!r}")
        return year, month, day

    return None


def _relative_date(text: str, now: datetime) -> tuple[int, int, int] | None:
    m = DAY_WORD_RE.search(text)
    if m:
        date = now.date() + (
            timedelta(days=1) if m.group(1).lower() == "tomorrow" else timedelta(0)
        )
        return date.year, date.month, date.day

    m = RELATIVE_RE.search(text)
    if not m:
        return None
    qualifier = (m.group(1) or "").lower()
    target = WEEKDAYS[m.group(2).lower()]
    delta = (target - now.weekday()) % 7
    if qualifier == "next" and delta == 0:
        delta = 7
    date = now.date() + timedelta(days=delta)
    return date.year, date.month, date.day


def _offset_for(naive: datetime, tzname: str) -> str:
    tz = ZoneInfo(tzname)
    first = naive.replace(tzinfo=tz, fold=0)
    second = naive.replace(tzinfo=tz, fold=1)
    off_first, off_second = first.utcoffset(), second.utcoffset()
    assert off_first is not None and off_second is not None
    if off_first == off_second:
        offset = off_first
    else:
        round_trip = first.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None)
        offset = off_first if round_trip == naive else off_second
    total = int(offset.total_seconds()) // 60
    sign = "+" if total >= 0 else "-"
    total = abs(total)
    return f"{sign}{total // 60:02d}:{total % 60:02d}"


def _resolve(record: dict[str, Any]) -> str:
    text = record["text"]
    now = _parse_now(record["now"]) if record.get("now") else None

    abbrev = ABBREV_RE.search(text)
    if abbrev:
        offset = ABBREVIATION_MINUTES[abbrev.group(1).upper()]
    elif ISO_Z_RE.search(text):
        offset = 0
    else:
        offset = None

    date_parts = _calendar_date(text, now, record.get("fmt"))
    if date_parts is None:
        if now is None:
            raise ValueError(f"relative date needs NOW in {text!r}")
        date_parts = _relative_date(text, now)
    if date_parts is None:
        raise ValueError(f"no date in {text!r}")

    hour, minute = _clock(text)
    naive = datetime(date_parts[0], date_parts[1], date_parts[2], hour, minute, 0)
    datetime.strptime(naive.strftime("%Y-%m-%d"), "%Y-%m-%d")  # calendar validity

    if offset is None:
        rendered = _offset_for(naive, record["tz"])
    else:
        sign = "+" if offset >= 0 else "-"
        absmin = abs(offset)
        rendered = f"{sign}{absmin // 60:02d}:{absmin % 60:02d}"

    return f"{naive.strftime('%Y-%m-%dT%H:%M:%S')}{rendered}"


DEV: list[dict[str, Any]] = [
    {"tier": "realistic", "tz": "UTC", "text": "2026-01-15 09:00"},
    {
        "tier": "realistic",
        "tz": "America/New_York",
        "now": "Fri 2026-01-02T09:00:00-05:00",
        "text": "next Friday at 3:30pm",
    },
    {"tier": "realistic", "tz": "America/New_York", "text": "July 15, 2026 at 9:05am"},
    {"tier": "adversarial", "tz": "America/New_York", "text": "March 8, 2026 5:00pm"},
    {
        "tier": "adversarial",
        "tz": "America/New_York",
        "text": "November 1, 2026 10:00am",
    },
    {"tier": "realistic", "tz": "Europe/London", "text": "10 July 2026 14:00"},
    {"tier": "realistic", "tz": "Asia/Tokyo", "text": "2026-05-04 09:30"},
    {
        "tier": "adversarial",
        "tz": "America/Los_Angeles",
        "text": "December 25, 2026 at 12:15am",
    },
    {
        "tier": "adversarial",
        "tz": "Europe/Berlin",
        "fmt": "DD/MM/YYYY",
        "text": "08/03/2026 14:30",
    },
    {"tier": "stress", "tz": "America/New_York", "text": "2026-03-08 02:30 EST"},
]


HELDOUT: list[dict[str, Any]] = [
    {"tier": "realistic", "tz": "UTC", "text": "2027-02-14T18:45:00Z"},
    {
        "tier": "realistic",
        "tz": "America/New_York",
        "now": "Tue 2027-02-02T08:00:00-05:00",
        "text": "next Monday at 11:00am",
    },
    {
        "tier": "realistic",
        "tz": "America/New_York",
        "now": "Wed 2027-06-30T09:00:00-04:00",
        "text": "this Friday 6:00pm",
    },
    {"tier": "adversarial", "tz": "America/New_York", "text": "March 14, 2027 2:30am"},
    {
        "tier": "adversarial",
        "tz": "America/New_York",
        "text": "November 7, 2027 1:30am",
    },
    {"tier": "realistic", "tz": "Europe/London", "text": "15 January 2028 08:45"},
    {"tier": "realistic", "tz": "Europe/London", "text": "March 26, 2028 10:00am"},
    {"tier": "adversarial", "tz": "Europe/London", "text": "29 October 2028 09:00"},
    {"tier": "realistic", "tz": "Asia/Tokyo", "text": "August 3, 2027 at 7:20pm"},
    {
        "tier": "adversarial",
        "tz": "Europe/Berlin",
        "fmt": "MM/DD/YYYY",
        "text": "03/08/2028 14:30",
    },
    {
        "tier": "adversarial",
        "tz": "Europe/Paris",
        "fmt": "DD/MM/YYYY",
        "text": "25/12/2026 00:15",
    },
    {"tier": "adversarial", "tz": "America/New_York", "text": "July 4, 2028 12:00pm"},
    {
        "tier": "realistic",
        "tz": "America/Los_Angeles",
        "now": "Sat 2029-01-06T10:00:00-08:00",
        "text": "next Wednesday at 8:15am",
    },
    {"tier": "realistic", "tz": "Asia/Kolkata", "text": "2027-09-19 06:05"},
    {"tier": "stress", "tz": "UTC", "text": "2028-08-15 09:00 PDT"},
    {
        "tier": "stress",
        "tz": "Europe/London",
        "now": "Thu 2030-10-24T12:00:00+01:00",
        "text": "next Tuesday at 9:00am",
    },
    {"tier": "stress", "tz": "America/Chicago", "text": "February 29, 2028 3:45pm"},
]


def _input(record: dict[str, Any]) -> str:
    lines = [f"TZ: {record['tz']}"]
    if record.get("now"):
        lines.append(f"NOW: {record['now']}")
    if record.get("fmt"):
        lines.append(f"FORMAT: {record['fmt']}")
    lines.append(f"TEXT: {record['text']}")
    return "\n".join(lines)


def generate_cases(split: str) -> list[dict[str, Any]]:
    pool = DEV if split == "dev" else HELDOUT
    cases: list[dict[str, Any]] = []
    for idx, record in enumerate(pool, start=1):
        cases.append(
            {
                "id": f"{split}-{record['tier']}-{idx:02d}",
                "tier": record["tier"],
                "input": _input(record),
                "expected": _resolve(record),
            }
        )
    return cases


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "heldout"], default="dev")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    cases = generate_cases(args.split)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        "\n".join(json.dumps(case, ensure_ascii=False) for case in cases) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(cases)} {args.split} cases to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
