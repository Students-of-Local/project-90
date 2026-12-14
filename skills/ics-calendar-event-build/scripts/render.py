#!/usr/bin/env python3
"""Deterministic renderer for ics-calendar-event-build.

The student copies one flat ten-key JSON card from a scheduling brief. This script owns
every mechanical step: timezone offset resolution, UTC conversion, the RRULE, the UID,
the VALARM, RFC 5545 escaping, line folding, and the final VCALENDAR text. It reads only
the reply file, never a case or an expected answer.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

CARD_KEYS = (
    "event_id",
    "summary",
    "start_date",
    "start_time",
    "duration_minutes",
    "tz_offset",
    "location",
    "recurrence",
    "recurrence_count",
    "reminder_minutes",
)

RESULT_KEYS = (
    "event_id",
    "uid",
    "dtstart_utc",
    "dtend_utc",
    "rrule",
    "reminder_minutes",
    "ics",
)

RECURRENCE = ("none", "daily", "weekly", "monthly", "weekdays")

BYDAY_WEEKDAYS = "BYDAY=MO,TU,WE,TH,FR"

ZONE_MINUTES = {
    "UTC": 0,
    "GMT": 0,
    "EST": -300,
    "EDT": -240,
    "CST": -360,
    "CDT": -300,
    "PST": -480,
    "PDT": -420,
    "CET": 60,
}

DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
TIME_RE = re.compile(r"^(\d{2}):(\d{2})$")
OFFSET_RE = re.compile(r"^([+-])(\d{2}):(\d{2})$")
EVENT_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")

PRODID = "-//P90//ics-calendar-event-build//EN"


def _fail(message: str) -> str:
    return "FIX: " + message


def _clean(value: str) -> str:
    return value.strip()


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _as_obj(text: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = (text or "").strip()
    if not raw:
        return None, [_fail("Input is empty. Copy the scheduling brief into one JSON card.")]
    if "```" in raw:
        for part in raw.split("```"):
            if "{" in part and "}" in part:
                raw = part
                break
    start, end = raw.find("{"), raw.rfind("}")
    if start >= 0 and end > start:
        raw = raw[start : end + 1]
    try:
        data = json.loads(raw)
    except ValueError:
        return None, [_fail("Input must be one JSON object using double-quoted keys and no trailing text.")]
    if not isinstance(data, dict):
        return None, [_fail("Input must be one JSON object, not a list or a bare value.")]
    return data, []


def _offset_minutes(raw: str) -> int | None:
    text = _clean(raw)
    zone = ZONE_MINUTES.get(text.upper())
    if zone is not None:
        return zone
    match = OFFSET_RE.fullmatch(text)
    if not match:
        return None
    hours, minutes = int(match.group(2)), int(match.group(3))
    if hours > 14 or minutes > 59:
        return None
    if hours == 14 and minutes != 0:
        return None
    sign = 1 if match.group(1) == "+" else -1
    return sign * (hours * 60 + minutes)


def _local_start(date_text: str, time_text: str) -> datetime | None:
    date_match = DATE_RE.fullmatch(date_text)
    time_match = TIME_RE.fullmatch(time_text)
    if not date_match or not time_match:
        return None
    try:
        return datetime(
            int(date_match.group(1)),
            int(date_match.group(2)),
            int(date_match.group(3)),
            int(time_match.group(1)),
            int(time_match.group(2)),
        )
    except ValueError:
        return None


def _rrule(recurrence: str, count: int) -> str | None:
    if recurrence == "none":
        return None
    if recurrence == "daily":
        return "FREQ=DAILY;COUNT=%d" % count
    if recurrence == "weekly":
        return "FREQ=WEEKLY;COUNT=%d" % count
    if recurrence == "monthly":
        return "FREQ=MONTHLY;COUNT=%d" % count
    return "FREQ=WEEKLY;%s;COUNT=%d" % (BYDAY_WEEKDAYS, count)


def _stamp(value: datetime) -> str:
    return value.strftime("%Y%m%dT%H%M%SZ")


def _escape(value: str) -> str:
    out = value.replace("\\", "\\\\")
    out = out.replace(";", "\\;")
    out = out.replace(",", "\\,")
    out = out.replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", "\\n")
    return out


def _fold(line: str) -> str:
    if len(line.encode("utf-8")) <= 75:
        return line
    parts: list[str] = []
    current = ""
    for char in line:
        if len((current + char).encode("utf-8")) > 75:
            parts.append(current)
            current = " " + char
        else:
            current += char
    parts.append(current)
    return "\r\n".join(parts)


def _ics(
    uid: str,
    summary: str,
    location: str,
    dtstart: str,
    dtend: str,
    rrule: str | None,
    reminder_minutes: int,
) -> str:
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:" + PRODID,
        "CALSCALE:GREGORIAN",
        "BEGIN:VEVENT",
        "UID:" + uid,
        "DTSTAMP:" + dtstart,
        "DTSTART:" + dtstart,
        "DTEND:" + dtend,
        "SUMMARY:" + _escape(summary),
    ]
    if location:
        lines.append("LOCATION:" + _escape(location))
    if rrule is not None:
        lines.append("RRULE:" + rrule)
    if reminder_minutes > 0:
        lines.extend(
            [
                "BEGIN:VALARM",
                "ACTION:DISPLAY",
                "DESCRIPTION:Reminder",
                "TRIGGER:-PT%dM" % reminder_minutes,
                "END:VALARM",
            ]
        )
    lines.extend(["END:VEVENT", "END:VCALENDAR"])
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"


def compute(card: Any) -> tuple[dict[str, Any] | None, list[str]]:
    if not isinstance(card, dict):
        return None, [_fail("Input must be one JSON object with the ten card keys.")]

    keys = set(card)
    missing = [key for key in CARD_KEYS if key not in keys]
    extra = sorted(keys - set(CARD_KEYS))
    fixes: list[str] = []
    if missing:
        fixes.append(_fail("Card is missing keys: " + ", ".join(missing) + "."))
    if extra:
        fixes.append(_fail("Card has unknown keys: " + ", ".join(extra) + "."))
    if missing or extra:
        return None, fixes

    for key in ("event_id", "summary", "start_date", "start_time", "tz_offset", "location", "recurrence"):
        if not isinstance(card[key], str):
            fixes.append(_fail(key + " must be a string."))
    for key in ("duration_minutes", "recurrence_count", "reminder_minutes"):
        if not _is_int(card[key]):
            fixes.append(_fail(key + " must be a whole number."))
    if fixes:
        return None, fixes

    event_id = _clean(card["event_id"])
    summary = _clean(card["summary"]).replace("\r\n", "\n")
    location = _clean(card["location"]).replace("\r\n", "\n")
    recurrence = _clean(card["recurrence"]).lower() or "none"
    duration = card["duration_minutes"]
    count = card["recurrence_count"]
    reminder = card["reminder_minutes"]

    if not event_id or not EVENT_ID_RE.fullmatch(event_id):
        fixes.append(_fail("event_id must be one token of letters, digits, dots, hyphens, or the underline character."))
    if not summary:
        fixes.append(_fail("summary must copy the Title line and cannot be empty."))
    local = _local_start(_clean(card["start_date"]), _clean(card["start_time"]))
    if local is None:
        if not DATE_RE.fullmatch(_clean(card["start_date"])):
            fixes.append(_fail("start_date must be a calendar date written as YYYY-MM-DD."))
        elif not TIME_RE.fullmatch(_clean(card["start_time"])):
            fixes.append(_fail("start_time must be a time written as HH:MM in 24-hour form."))
        else:
            fixes.append(_fail("start_date and start_time must be a real calendar date and time."))
    offset = _offset_minutes(card["tz_offset"])
    if offset is None:
        fixes.append(_fail("tz_offset must be UTC, GMT, EST, EDT, CST, CDT, PST, PDT, CET, or an offset such as -05:00."))
    if duration < 1 or duration > 10080:
        fixes.append(_fail("duration_minutes must be between one and one thousand eighty."))
    if recurrence not in RECURRENCE:
        fixes.append(_fail("recurrence must be one of none, daily, weekly, monthly, weekdays."))
    if count < 0 or count > 1000:
        fixes.append(_fail("recurrence_count must be a whole number from zero to one thousand."))
    elif recurrence != "none" and count < 1:
        fixes.append(_fail("recurrence_count must be at least one when the event repeats."))
    if reminder < 0 or reminder > 10080:
        fixes.append(_fail("reminder_minutes must be a whole number from zero to one thousand eighty."))
    if fixes:
        return None, fixes

    start_utc = local - timedelta(minutes=offset)
    end_utc = start_utc + timedelta(minutes=duration)
    dtstart = _stamp(start_utc)
    dtend = _stamp(end_utc)
    uid = event_id + "@p90.local"
    rule = _rrule(recurrence, count if recurrence != "none" else 0)
    text = _ics(uid, summary, location, dtstart, dtend, rule, reminder)
    result: dict[str, Any] = {
        "event_id": event_id,
        "uid": uid,
        "dtstart_utc": dtstart,
        "dtend_utc": dtend,
        "rrule": rule,
        "reminder_minutes": reminder,
        "ics": text,
    }
    return result, []


def render_text(text: str) -> tuple[dict[str, Any] | None, list[str]]:
    card, fixes = _as_obj(text)
    if card is None:
        return None, fixes
    return compute(card)


def render_card_json(text: str) -> tuple[str, list[str]]:
    result, fixes = render_text(text)
    if result is None:
        return "", fixes
    return json.dumps(result, ensure_ascii=False), []


def main() -> int:
    parser = argparse.ArgumentParser(description="Render a scheduling card as a canonical event JSON with an .ics body.")
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        text = Path(args.input).read_text(encoding="utf-8")
    except OSError:
        print(_fail("Cannot read the input file."))
        return 1
    result, fixes = render_text(text)
    if result is None:
        print("\n".join(fixes))
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
