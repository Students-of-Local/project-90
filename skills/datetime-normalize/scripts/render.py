#!/usr/bin/env python3
"""Deterministic renderer for the datetime-normalize skill.

Turns a structured local-time card:
  {"date": "YYYY-MM-DD", "now_date": "", "relative": "", "time": "HH:MM:SS", "tz": "...", "abbr": ""}
into an exact RFC 3339 timestamp with numeric UTC offset, computing BOTH relative weekday
dates AND IANA DST transitions deterministically in Python so a <=3B model never does
weekday or DST math in its head.

Also accepts a pre-formatted RFC 3339 string or {"datetime": "..."} for direct verification, and an
explicit `date` written as a month name (`July 15, 2026`, `15 July 2026`, `Jul 15`) as well as ISO.
"""

from __future__ import annotations

import argparse
import calendar
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

RFC3339_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$")
DATE_RE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?(?:\s*([aApP][mM]))?$")
OFFSET_RE = re.compile(r"^[+-]\d{2}:\d{2}$")
EMPTY_TOKENS = {"", "none", "null", "n/a", "na", "-"}
EXAMPLE = "2035-06-14T11:20:00+00:00"

MONTH_NUMBERS: dict[str, int] = {
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sept": 9, "sep": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}
# "July 15, 2026", "15 July 2026", "July 15th 2026", "Jul 15", "Sunday, November 1, 2026" - a month
# name with a day is a calendar date.
MONTH_DAY_RE = re.compile(
    r"^(?:(?:mon(?:day)?|tue(?:s|sday)?|wed(?:nesday)?|thu(?:r|rs|rsday)?|fri(?:day)?|sat(?:urday)?"
    r"|sun(?:day)?)\.?,?\s+)?(?:(?P<month1>[A-Za-z]+)\.?\s+(?P<day1>\d{1,2})(?:st|nd|rd|th)?"
    r"|(?P<day2>\d{1,2})(?:st|nd|rd|th)?\s+(?P<month2>[A-Za-z]+)\.?)"
    r"(?:\s*,?\s*(?P<year>\d{4}))?$",
    re.IGNORECASE,
)

WEEKDAYS: dict[str, int] = {
    "mon": 0, "monday": 0,
    "tue": 1, "tues": 1, "tuesday": 1,
    "wed": 2, "wednesday": 2,
    "thu": 3, "thur": 3, "thurs": 3, "thursday": 3,
    "fri": 4, "friday": 4,
    "sat": 5, "saturday": 5,
    "sun": 6, "sunday": 6,
}

ABBR_OFFSETS: dict[str, int] = {
    "UTC": 0,
    "GMT": 0,
    "Z": 0,
    "EST": -5 * 60,
    "EDT": -4 * 60,
    "CST": -6 * 60,
    "CDT": -5 * 60,
    "MST": -7 * 60,
    "MDT": -6 * 60,
    "PST": -8 * 60,
    "PDT": -7 * 60,
    "AKST": -9 * 60,
    "AKDT": -8 * 60,
    "HST": -10 * 60,
    "BST": 1 * 60,
    "CET": 1 * 60,
    "CEST": 2 * 60,
    "EET": 2 * 60,
    "EEST": 3 * 60,
    "JST": 9 * 60,
    "KST": 9 * 60,
    "IST": 5 * 60 + 30,
    "AEST": 10 * 60,
    "AEDT": 11 * 60,
}

TZ_RULES: dict[str, tuple[int, int, str]] = {
    "UTC": (0, 0, "fixed"),
    "Etc/UTC": (0, 0, "fixed"),
    "Etc/GMT": (0, 0, "fixed"),
    "GMT": (0, 0, "fixed"),
    "America/Phoenix": (-7 * 60, -7 * 60, "fixed"),
    "America/Mexico_City": (-6 * 60, -6 * 60, "fixed"),
    "America/Bogota": (-5 * 60, -5 * 60, "fixed"),
    "America/Lima": (-5 * 60, -5 * 60, "fixed"),
    "America/Sao_Paulo": (-3 * 60, -3 * 60, "fixed"),
    "America/Argentina/Buenos_Aires": (-3 * 60, -3 * 60, "fixed"),
    "Pacific/Honolulu": (-10 * 60, -10 * 60, "fixed"),
    "Africa/Lagos": (1 * 60, 1 * 60, "fixed"),
    "Africa/Johannesburg": (2 * 60, 2 * 60, "fixed"),
    "Africa/Nairobi": (3 * 60, 3 * 60, "fixed"),
    "Asia/Riyadh": (3 * 60, 3 * 60, "fixed"),
    "Asia/Dubai": (4 * 60, 4 * 60, "fixed"),
    "Asia/Kolkata": (5 * 60 + 30, 5 * 60 + 30, "fixed"),
    "Asia/Calcutta": (5 * 60 + 30, 5 * 60 + 30, "fixed"),
    "Asia/Bangkok": (7 * 60, 7 * 60, "fixed"),
    "Asia/Jakarta": (7 * 60, 7 * 60, "fixed"),
    "Asia/Shanghai": (8 * 60, 8 * 60, "fixed"),
    "Asia/Hong_Kong": (8 * 60, 8 * 60, "fixed"),
    "Asia/Singapore": (8 * 60, 8 * 60, "fixed"),
    "Asia/Taipei": (8 * 60, 8 * 60, "fixed"),
    "Asia/Tokyo": (9 * 60, 9 * 60, "fixed"),
    "Asia/Seoul": (9 * 60, 9 * 60, "fixed"),
    "Australia/Brisbane": (10 * 60, 10 * 60, "fixed"),
    "Australia/Perth": (8 * 60, 8 * 60, "fixed"),
    "America/New_York": (-5 * 60, -4 * 60, "us"),
    "America/Detroit": (-5 * 60, -4 * 60, "us"),
    "America/Toronto": (-5 * 60, -4 * 60, "us"),
    "America/Chicago": (-6 * 60, -5 * 60, "us"),
    "America/Winnipeg": (-6 * 60, -5 * 60, "us"),
    "America/Denver": (-7 * 60, -6 * 60, "us"),
    "America/Edmonton": (-7 * 60, -6 * 60, "us"),
    "America/Los_Angeles": (-8 * 60, -7 * 60, "us"),
    "America/Vancouver": (-8 * 60, -7 * 60, "us"),
    "America/Anchorage": (-9 * 60, -8 * 60, "us"),
    "America/Halifax": (-4 * 60, -3 * 60, "us"),
    "Europe/London": (0, 60, "eu"),
    "Europe/Dublin": (0, 60, "eu"),
    "Europe/Lisbon": (0, 60, "eu"),
    "Europe/Paris": (60, 120, "eu"),
    "Europe/Berlin": (60, 120, "eu"),
    "Europe/Madrid": (60, 120, "eu"),
    "Europe/Rome": (60, 120, "eu"),
    "Europe/Amsterdam": (60, 120, "eu"),
    "Europe/Brussels": (60, 120, "eu"),
    "Europe/Zurich": (60, 120, "eu"),
    "Europe/Vienna": (60, 120, "eu"),
    "Europe/Stockholm": (60, 120, "eu"),
    "Europe/Oslo": (60, 120, "eu"),
    "Europe/Copenhagen": (60, 120, "eu"),
    "Europe/Prague": (60, 120, "eu"),
    "Europe/Warsaw": (60, 120, "eu"),
    "Europe/Budapest": (60, 120, "eu"),
    "Europe/Helsinki": (120, 180, "eu"),
    "Europe/Athens": (120, 180, "eu"),
    "Europe/Bucharest": (120, 180, "eu"),
    "Australia/Sydney": (10 * 60, 11 * 60, "au"),
    "Australia/Melbourne": (10 * 60, 11 * 60, "au"),
    "Australia/Hobart": (10 * 60, 11 * 60, "au"),
    "Australia/Adelaide": (9 * 60 + 30, 10 * 60 + 30, "au"),
    "Pacific/Auckland": (12 * 60, 13 * 60, "nz"),
}


def nth_sunday(year: int, month: int, n: int) -> date:
    first_wd, _ = calendar.monthrange(year, month)
    offset = (6 - first_wd) % 7
    day = 1 + offset + 7 * (n - 1)
    return date(year, month, day)


def last_sunday(year: int, month: int) -> date:
    _, ndays = calendar.monthrange(year, month)
    last_d = date(year, month, ndays)
    offset = (last_d.weekday() - 6) % 7
    return date(year, month, ndays - offset)


def format_offset(minutes: int) -> str:
    sign = "+" if minutes >= 0 else "-"
    total = abs(minutes)
    hh, mm = divmod(total, 60)
    return f"{sign}{hh:02d}:{mm:02d}"


def resolve_named_date(text: str, fallback_year: int | None) -> date | None:
    m = MONTH_DAY_RE.fullmatch(text.strip())
    if not m:
        return None
    if m.group("month1"):
        month_name, day_text, year_text = m.group("month1"), m.group("day1"), m.group("year")
    else:
        month_name, day_text, year_text = m.group("month2"), m.group("day2"), m.group("year")
    month = MONTH_NUMBERS.get(month_name.lower())
    if month is None:
        return None
    year = int(year_text) if year_text else fallback_year
    if year is None:
        return None
    try:
        return date(year, month, int(day_text))
    except ValueError:
        return None


def resolve_relative_date(now_d: date, phrase: str) -> date | None:
    p = re.sub(r"\s+", " ", phrase.strip().lower())
    if not p:
        return None
    if p == "today":
        return now_d
    if p == "tomorrow":
        return now_d + timedelta(days=1)
    if p == "yesterday":
        return now_d - timedelta(days=1)
    m_in = re.fullmatch(r"in\s+(\d+)\s+days?", p)
    if m_in:
        return now_d + timedelta(days=int(m_in.group(1)))
    tokens = p.split()
    if len(tokens) == 2 and tokens[0] == "next" and tokens[1] in WEEKDAYS:
        target = WEEKDAYS[tokens[1]]
        delta = (target - now_d.weekday()) % 7
        if delta == 0:
            delta = 7
        return now_d + timedelta(days=delta)
    if len(tokens) == 2 and tokens[0] == "this" and tokens[1] in WEEKDAYS:
        target = WEEKDAYS[tokens[1]]
        delta = (target - now_d.weekday()) % 7
        return now_d + timedelta(days=delta)
    if len(tokens) == 1 and tokens[0] in WEEKDAYS:
        target = WEEKDAYS[tokens[0]]
        delta = (target - now_d.weekday()) % 7
        return now_d + timedelta(days=delta)
    return None


def resolve_offset_minutes(dt: datetime, tz: str, abbr: str) -> int | None:
    clean_abbr = abbr.strip().upper()
    if clean_abbr:
        if OFFSET_RE.fullmatch(clean_abbr):
            sign = 1 if clean_abbr[0] == "+" else -1
            return sign * (int(clean_abbr[1:3]) * 60 + int(clean_abbr[4:6]))
        if clean_abbr in ABBR_OFFSETS:
            return ABBR_OFFSETS[clean_abbr]
        return None

    rule = TZ_RULES.get(tz.strip())
    if rule is None:
        return None
    std_min, dst_min, family = rule
    if family == "fixed":
        return std_min

    y = dt.year
    d = dt.date()
    hm = (dt.hour, dt.minute, dt.second)

    if family == "us":
        spring = nth_sunday(y, 3, 2)
        fall = nth_sunday(y, 11, 1)
        if d < spring or d > fall:
            return std_min
        if d == spring:
            return dst_min if hm >= (2, 0, 0) else std_min
        if d == fall:
            return dst_min if hm < (2, 0, 0) else std_min
        return dst_min

    if family == "eu":
        spring = last_sunday(y, 3)
        fall = last_sunday(y, 10)
        spring_local_h = 1 + (std_min // 60)
        fall_end_local_h = 1 + (dst_min // 60)
        if d < spring or d > fall:
            return std_min
        if d == spring:
            return dst_min if hm >= (spring_local_h, 0, 0) else std_min
        if d == fall:
            return dst_min if hm < (fall_end_local_h, 0, 0) else std_min
        return dst_min

    if family == "au":
        fall_end = nth_sunday(y, 4, 1)
        spring_start = nth_sunday(y, 10, 1)
        if d < fall_end:
            return dst_min
        if d == fall_end:
            return dst_min if hm < (3, 0, 0) else std_min
        if d > spring_start:
            return dst_min
        if d == spring_start:
            return dst_min if hm >= (2, 0, 0) else std_min
        return std_min

    if family == "nz":
        fall_end = nth_sunday(y, 4, 1)
        spring_start = last_sunday(y, 9)
        if d < fall_end:
            return dst_min
        if d == fall_end:
            return dst_min if hm < (3, 0, 0) else std_min
        if d > spring_start:
            return dst_min
        if d == spring_start:
            return dst_min if hm >= (2, 0, 0) else std_min
        return std_min

    return std_min


def extract_object(raw: str) -> dict[str, Any] | None:
    text = raw.strip()
    if not text:
        return None
    candidates = [text]
    fenced = re.findall(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    candidates.extend(part.strip() for part in fenced)
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        candidates.append(text[start : end + 1])
    for candidate in candidates:
        try:
            data = json.loads(candidate)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(data, dict):
            return data
    return None


def shape_fix_rfc3339(text: str) -> str | None:
    if not RFC3339_RE.fullmatch(text):
        return (
            "FIX: `datetime` must be YYYY-MM-DDTHH:MM:SS followed by a numeric offset like "
            f"-05:00 or +09:00. Example: {EXAMPLE}."
        )
    try:
        datetime.strptime(text, "%Y-%m-%dT%H:%M:%S%z")
    except ValueError:
        return (
            "FIX: `datetime` is not a real calendar moment. Check the month, day (including "
            "leap years), hour 00-23, minute 00-59, second 00-59."
        )
    sign = 1 if text[19] == "+" else -1
    hh = int(text[20:22])
    mm = int(text[23:25])
    minutes = sign * (hh * 60 + mm)
    if mm > 59 or hh > 14 or minutes < -12 * 60 or minutes > 14 * 60:
        return "FIX: The UTC offset must be within -12:00 to +14:00, with minutes 00-59."
    if text.endswith("-00:00"):
        return "FIX: Write UTC as +00:00, not -00:00."
    return None


def render_card(data: dict[str, Any]) -> tuple[str | None, str | None]:
    if "datetime" in data and "time" not in data:
        val = data.get("datetime")
        if not isinstance(val, str) or not val.strip():
            return None, "FIX: `datetime` must be a non-empty string."
        clean = val.strip()
        fix = shape_fix_rfc3339(clean)
        if fix:
            return None, fix
        return clean, None

    for key in ("date", "now_date", "relative", "time", "tz", "abbr"):
        if key not in data:
            return None, f"FIX: Missing key `{key}`. Output date, now_date, relative, time, tz, and abbr."
        if not isinstance(data[key], str):
            return None, f"FIX: `{key}` must be a JSON string."

    d_str = data["date"].strip()
    now_str = data["now_date"].strip()
    rel_str = data["relative"].strip()
    t_str = data["time"].strip()
    tz_str = data["tz"].strip()
    abbr_str = data["abbr"].strip()

    if rel_str.lower() in EMPTY_TOKENS:
        rel_str = ""
    if abbr_str.lower() in EMPTY_TOKENS:
        abbr_str = ""
    if now_str.lower() in EMPTY_TOKENS:
        now_str = ""
    if d_str.lower() in EMPTY_TOKENS:
        d_str = ""

    resolved_d: date | None = None
    if rel_str:
        m_now = DATE_RE.fullmatch(now_str)
        if not m_now:
            return None, "FIX: When `relative` is set, `now_date` must be the ISO YYYY-MM-DD date from the NOW line."
        try:
            now_d = date(int(m_now.group(1)), int(m_now.group(2)), int(m_now.group(3)))
        except ValueError:
            return None, "FIX: `now_date` is not a valid calendar date."
        resolved_d = resolve_relative_date(now_d, rel_str)
        if resolved_d is None:
            return None, "FIX: `relative` must be today, tomorrow, yesterday, next <weekday>, this <weekday>, or <weekday>."
    else:
        m_date = DATE_RE.fullmatch(d_str)
        if m_date:
            try:
                resolved_d = date(int(m_date.group(1)), int(m_date.group(2)), int(m_date.group(3)))
            except ValueError:
                return None, "FIX: `date` is not a real calendar date."
        else:
            fallback_year: int | None = None
            m_now = DATE_RE.fullmatch(now_str)
            if m_now:
                fallback_year = int(m_now.group(1))
            resolved_d = resolve_named_date(d_str, fallback_year)
            if resolved_d is None:
                if not d_str and now_str:
                    return None, (
                        "FIX: `date` is empty while `now_date` is set. TEXT names a calendar date, so put "
                        "its ISO YYYY-MM-DD in `date` and leave `now_date` empty; if TEXT is instead a "
                        "relative word like today or next Friday, put that word in `relative`."
                    )
                if not d_str:
                    return None, (
                        "FIX: `date` is empty but TEXT names a calendar date. Write it as ISO YYYY-MM-DD "
                        "(January 01 .. December 12; \"July 15, 2026\" -> \"2026-07-15\") and keep `relative` empty."
                    )
                return None, (
                    "FIX: `date` must be ISO YYYY-MM-DD when `relative` is empty "
                    "(a month name like \"July 15, 2026\" converts to \"2026-07-15\")."
                )

    m_time = TIME_RE.fullmatch(t_str)
    if not m_time:
        return None, "FIX: `time` must be 24-hour HH:MM:SS (for example 11:20:00)."
    hh, mm, ss = int(m_time.group(1)), int(m_time.group(2)), int(m_time.group(3) or "0")
    ampm = (m_time.group(4) or "").lower()
    if ampm == "am":
        if hh == 12:
            hh = 0
    elif ampm == "pm":
        if 1 <= hh <= 11:
            hh += 12
    try:
        dt = datetime(resolved_d.year, resolved_d.month, resolved_d.day, hh, mm, ss)
    except ValueError:
        return None, "FIX: `time` hour must be 00-23, minute 00-59, second 00-59."

    offset_min = resolve_offset_minutes(dt, tz_str, abbr_str)
    if offset_min is None:
        if abbr_str:
            return None, "FIX: `abbr` is not a recognized timezone abbreviation (or leave it empty string if TEXT has no abbreviation)."
        return None, "FIX: `tz` is not a recognized IANA timezone; copy the exact TZ line from the input."

    return f"{dt.strftime('%Y-%m-%dT%H:%M:%S')}{format_offset(offset_min)}", None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")

    bare = raw.strip()
    if RFC3339_RE.fullmatch(bare) and shape_fix_rfc3339(bare) is None:
        print(bare)
        return 0

    data = extract_object(raw)
    if data is None:
        print(
            'FIX: Output one raw JSON object: {"date":"2035-06-14","now_date":"","relative":"","time":"11:20:00","tz":"UTC","abbr":""}'
        )
        return 1

    rendered, fix = render_card(data)
    if fix is not None or rendered is None:
        print(fix or "FIX: Invalid datetime card.")
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
