#!/usr/bin/env python3
"""Deterministic two-layer checker for the ics-calendar-event-build skill.

Layer 1 (`runtime`) reads the scheduling brief and the rendered event JSON. It enforces
the exact key set and scalar types, resolves the brief's date, time, duration, zone,
recurrence, and reminder itself, compares every rendered field, and validates the
VCALENDAR structure and fold width.
Layer 2 (`grade`) runs Layer 1, then compares every field and the complete .ics body with
the hidden expected record, exactly.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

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
STAMP_RE = re.compile(r"^\d{8}T\d{6}Z$")

PRODID = "-//P90//ics-calendar-event-build//EN"

BRIEF_LABELS = {
    "event id": "event_id",
    "title": "summary",
    "date": "start_date",
    "start time": "start_time",
    "duration minutes": "duration_minutes",
    "time zone": "tz_offset",
    "location": "location",
    "recurrence": "recurrence",
    "repeat count": "recurrence_count",
    "reminder minutes": "reminder_minutes",
}

FIELD_FIX = {
    "event_id": "FIX: event_id must copy the Event ID line exactly.",
    "uid": "FIX: uid must be the event_id followed by the p90.local domain.",
    "dtstart_utc": "FIX: dtstart_utc must convert the Date, Start time, and Time zone lines to UTC.",
    "dtend_utc": "FIX: dtend_utc must add Duration minutes to the UTC start.",
    "rrule": "FIX: rrule must follow the Recurrence and Repeat count lines.",
    "reminder_minutes": "FIX: reminder_minutes must copy the Reminder minutes line, or zero when it is absent.",
    "ics": "FIX: ics must embed the UID, DTSTART, DTEND, SUMMARY, RRULE, and alarm for this event.",
}


def _fail(message: str) -> str:
    return "FIX: " + message


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _clean(value: str) -> str:
    return value.strip()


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


def _parse_output(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = (output or "").strip()
    if not raw:
        return None, [_fail("Output is empty. The renderer must print one event JSON object.")]
    if "```" in raw:
        return None, [_fail("Output must be one raw JSON object with no code fence.")]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [_fail("Output must be one JSON object with no words before or after it.")]
    try:
        data = json.loads(raw)
    except ValueError:
        return None, [_fail("Output is not valid JSON.")]
    if not isinstance(data, dict):
        return None, [_fail("Output must be one JSON object.")]
    return data, []


def _type_fixes(data: dict[str, Any]) -> list[str]:
    keys = set(data)
    missing = [key for key in RESULT_KEYS if key not in keys]
    extra = sorted(keys - set(RESULT_KEYS))
    fixes: list[str] = []
    if missing:
        fixes.append(_fail("Output is missing keys: " + ", ".join(missing) + "."))
    if extra:
        fixes.append(_fail("Output has unknown keys: " + ", ".join(extra) + "."))
    if missing or extra:
        return fixes
    for key in ("event_id", "uid", "dtstart_utc", "dtend_utc", "ics"):
        if not isinstance(data[key], str) or not data[key]:
            fixes.append(_fail(key + " must be a non-empty string."))
    if data["rrule"] is not None and not isinstance(data["rrule"], str):
        fixes.append(_fail("rrule must be text or null."))
    if not _is_int(data["reminder_minutes"]) or data["reminder_minutes"] < 0:
        fixes.append(_fail("reminder_minutes must be a whole number of zero or more."))
    if fixes:
        return fixes
    if not EVENT_ID_RE.fullmatch(data["event_id"]):
        fixes.append(_fail("event_id must be one token of letters, digits, dots, hyphens, or the underline character."))
    if not STAMP_RE.fullmatch(data["dtstart_utc"]):
        fixes.append(_fail("dtstart_utc must be a compact UTC timestamp ending in Z."))
    if not STAMP_RE.fullmatch(data["dtend_utc"]):
        fixes.append(_fail("dtend_utc must be a compact UTC timestamp ending in Z."))
    else:
        try:
            if datetime.strptime(data["dtstart_utc"], "%Y%m%dT%H%M%SZ") >= datetime.strptime(
                data["dtend_utc"], "%Y%m%dT%H%M%SZ"
            ):
                fixes.append(_fail("dtend_utc must be later than dtstart_utc."))
        except ValueError:
            fixes.append(_fail("dtstart_utc and dtend_utc must be real UTC timestamps."))
    return fixes


def _parse_brief(text: str) -> tuple[dict[str, Any] | None, list[str]]:
    fields: dict[str, str] = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        label, value = line.split(":", 1)
        fields[label.strip().lower()] = value.strip()

    required = ("event id", "title", "date", "start time", "duration minutes", "time zone")
    missing = [label for label in required if not fields.get(label)]
    if missing:
        return None, [_fail("The brief is missing these lines: " + ", ".join(missing) + ".")]

    card: dict[str, Any] = {
        "event_id": fields["event id"],
        "summary": fields["title"],
        "start_date": fields["date"],
        "start_time": fields["start time"],
        "duration_minutes": fields["duration minutes"],
        "tz_offset": fields["time zone"],
        "location": fields.get("location", ""),
        "recurrence": fields.get("recurrence", "") or "none",
        "recurrence_count": fields.get("repeat count", "") or "0",
        "reminder_minutes": fields.get("reminder minutes", "") or "0",
    }
    for key in ("duration_minutes", "recurrence_count", "reminder_minutes"):
        value = str(card[key]).strip()
        if not re.fullmatch(r"\d+", value):
            return None, [_fail("The brief " + key + " must be a whole number.")]
        card[key] = int(value)
    return card, []


def _from_brief(card: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
    event_id = _clean(card["event_id"])
    summary = _clean(card["summary"]).replace("\r\n", "\n")
    location = _clean(card["location"]).replace("\r\n", "\n")
    recurrence = _clean(card["recurrence"]).lower() or "none"
    duration = card["duration_minutes"]
    count = card["recurrence_count"]
    reminder = card["reminder_minutes"]
    fixes: list[str] = []

    if not event_id or not EVENT_ID_RE.fullmatch(event_id):
        fixes.append(_fail("event_id must be one token of letters, digits, dots, hyphens, or the underline character."))
    if not summary:
        fixes.append(_fail("summary must copy the Title line and cannot be empty."))
    local = _local_start(_clean(card["start_date"]), _clean(card["start_time"]))
    if local is None:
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
    return {
        "event_id": event_id,
        "uid": uid,
        "dtstart_utc": dtstart,
        "dtend_utc": dtend,
        "rrule": rule,
        "reminder_minutes": reminder,
        "ics": _ics(uid, summary, location, dtstart, dtend, rule, reminder),
    }, []


def _unfold(ics: str) -> list[str]:
    lines: list[str] = []
    for line in ics.split("\r\n"):
        if line.startswith(" ") and lines:
            lines[-1] += line[1:]
        else:
            lines.append(line)
    return lines


def _ics_fixes(ics: str, data: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    if "\n" in ics.replace("\r\n", "") or "\r" in ics.replace("\r\n", ""):
        fixes.append(_fail("ics must use CRLF line endings only."))
    if not ics.endswith("\r\n"):
        fixes.append(_fail("ics must end with a CRLF line ending."))
    body = ics[:-2] if ics.endswith("\r\n") else ics
    for line in body.split("\r\n"):
        if len(line.encode("utf-8")) > 75:
            fixes.append(_fail("ics lines must stay within the fold width in bytes."))
            break
    lines = _unfold(body)
    if not lines or lines[0] != "BEGIN:VCALENDAR":
        fixes.append(_fail("ics must start with BEGIN:VCALENDAR."))
    if not lines or lines[-1] != "END:VCALENDAR":
        fixes.append(_fail("ics must end with END:VCALENDAR."))
    if "VERSION:2.0" not in lines:
        fixes.append(_fail("ics must contain the VERSION line."))
    if lines.count("BEGIN:VEVENT") != 1 or lines.count("END:VEVENT") != 1:
        fixes.append(_fail("ics must hold exactly one VEVENT."))
    for prefix, key in (("UID:", "uid"), ("DTSTART:", "dtstart_utc"), ("DTEND:", "dtend_utc")):
        found = [line for line in lines if line.startswith(prefix)]
        if found != [prefix + data[key]]:
            fixes.append(_fail("ics " + key + " line must match the JSON field."))
    if data["rrule"] is None:
        if any(line.startswith("RRULE:") for line in lines):
            fixes.append(_fail("ics must not carry an RRULE when rrule is null."))
    else:
        found = [line for line in lines if line.startswith("RRULE:")]
        if found != ["RRULE:" + data["rrule"]]:
            fixes.append(_fail("ics RRULE line must match rrule."))
    alarms = lines.count("BEGIN:VALARM")
    if data["reminder_minutes"] > 0:
        if alarms != 1:
            fixes.append(_fail("ics must carry one VALARM when reminder_minutes is above zero."))
        else:
            trigger = "-PT%dM" % data["reminder_minutes"]
            if "TRIGGER:" + trigger not in lines:
                fixes.append(_fail("ics TRIGGER line must match reminder_minutes."))
    elif alarms:
        fixes.append(_fail("ics must not carry a VALARM when reminder_minutes is zero."))
    if not any(line.startswith("SUMMARY:") for line in lines):
        fixes.append(_fail("ics must carry a SUMMARY line."))
    return fixes


def check_runtime(input_text: Any, output: str) -> list[str]:
    data, fixes = _parse_output(str(output))
    if data is None:
        return fixes
    fixes = _type_fixes(data)
    if fixes:
        return fixes
    card, fixes = _parse_brief(str(input_text))
    if card is None:
        return fixes
    expected, fixes = _from_brief(card)
    if expected is None:
        return fixes
    for key in RESULT_KEYS:
        if data[key] != expected[key]:
            fixes.append(FIELD_FIX[key])
    if fixes:
        return fixes
    return _ics_fixes(data["ics"], data)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    fixes = check_runtime(case.get("input", ""), output)
    if fixes:
        return fixes
    data, parse_fixes = _parse_output(str(output))
    if data is None:
        return parse_fixes
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return [_fail("The expected record is not a JSON object.")]
    extra = sorted(set(data) - set(expected))
    if extra:
        return [_fail("Output has unknown keys: " + ", ".join(extra) + ".")]
    for key in RESULT_KEYS:
        if key not in expected:
            return [_fail("The expected record is missing " + key + ".")]
        if data.get(key) != expected[key]:
            return [FIELD_FIX[key]]
    return []


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        output = Path(args.output).read_text(encoding="utf-8")
    except (OSError, ValueError):
        print(_fail("Cannot read the checker inputs."))
        return 1
    issues = check_runtime(case.get("input", ""), output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
