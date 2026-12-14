#!/usr/bin/env python3
"""Deterministic renderer for cron-schedule-audit.

Pure function of --input ONLY. A <=3B student model copies seven labeled values from a
backup or cron operations brief into one flat JSON card. This script owns ALL schedule and
clock math: strict 5-field cron parsing, exact next fire times in UTC, snapshot age, RPO
breach, last-run failure, the health status, and the English cadence summary. The model
never parses cron and never computes a time.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REQUIRED_KEYS = (
    "job_id",
    "cron_expr",
    "now_utc",
    "last_success_utc",
    "max_age_hours",
    "next_count",
    "exit_code",
)
CORE_KEYS = REQUIRED_KEYS[:5]
ALLOWED_KEYS = set(REQUIRED_KEYS)
DEFAULT_NEXT_COUNT = 3
DEFAULT_EXIT_CODE = 0
MIN_NEXT_COUNT = 1
MAX_NEXT_COUNT = 5
MAX_JOB_ID_CHARS = 100
MAX_LOOKAHEAD_DAYS = 366 * 12 + 3

STAMP_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})Z$")
INT_TEXT_RE = re.compile(r"^[+]?(\d+)(?:\.0+)?$")
CRON_STEP_RE = re.compile(r"^\*/(\d+)$")
CRON_RANGE_STEP_RE = re.compile(r"^(\d+)-(\d+)/(\d+)$")
CRON_RANGE_RE = re.compile(r"^(\d+)-(\d+)$")

DAY_NAMES = (
    "Sunday",
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
)
MONTH_NAMES = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)
FIELD_NAMES = ("minute", "hour", "day-of-month", "month", "day-of-week")
FIELD_BOUNDS = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))


def _parse_stamp(raw: Any, field: str) -> tuple[datetime | None, str | None]:
    if not isinstance(raw, str):
        return None, f"FIX: {field} must be an ISO UTC timestamp like YYYY-MM-DDTHH:MM:SSZ."
    m = STAMP_RE.fullmatch(raw.strip())
    if not m:
        return (
            None,
            f"FIX: {field} must be an ISO UTC timestamp like YYYY-MM-DDTHH:MM:SSZ.",
        )
    try:
        stamp = datetime(
            int(m.group(1)),
            int(m.group(2)),
            int(m.group(3)),
            int(m.group(4)),
            int(m.group(5)),
            int(m.group(6)),
            tzinfo=timezone.utc,
        )
    except ValueError:
        return None, f"FIX: {field} is not a real UTC date and time."
    return stamp, None


def _parse_whole(raw: Any, field: str) -> tuple[int | None, str | None]:
    if isinstance(raw, bool):
        return None, f"FIX: {field} must be a whole number."
    if isinstance(raw, int):
        return raw, None
    if isinstance(raw, float):
        if not math.isfinite(raw) or raw != int(raw):
            return None, f"FIX: {field} must be a whole number."
        return int(raw), None
    if isinstance(raw, str):
        m = INT_TEXT_RE.fullmatch(raw.strip())
        if m:
            return int(m.group(1)), None
    return None, f"FIX: {field} must be a whole number."


def _parse_number(raw: Any, field: str) -> tuple[float | None, str | None]:
    if isinstance(raw, bool):
        return None, f"FIX: {field} must be a number."
    if isinstance(raw, (int, float)):
        value = float(raw)
    elif isinstance(raw, str) and INT_TEXT_RE.fullmatch(raw.strip()):
        value = float(raw.strip())
    else:
        return None, f"FIX: {field} must be a number."
    if not math.isfinite(value) or value < 0:
        return None, f"FIX: {field} must be zero or a positive number."
    return value, None


def _field_values(
    text: str, index: int, expr: str
) -> tuple[frozenset[int] | None, str | None]:
    """Parse one cron field: *, */step, a, a-b, a-b/step, and comma lists of those."""
    field = FIELD_NAMES[index]
    lo, hi = FIELD_BOUNDS[index]
    values: set[int] = set()
    for term in text.split(","):
        if not term:
            return None, (
                f"FIX: cron_expr {field} field {text!r} has an empty list item. "
                "Use 5-field cron like */15 * * * *."
            )
        if "/" in term:
            parts = term.split("/")
            if len(parts) != 2 or not parts[1].isdigit() or int(parts[1]) < 1:
                return None, (
                    f"FIX: cron_expr {field} field {term!r} is not valid standard cron. "
                    "Use *, */step, a, a-b, a-b/step, or a comma list."
                )
            step = int(parts[1])
            base = parts[0]
            if base == "*":
                start, end = lo, hi
            else:
                m = CRON_RANGE_STEP_RE.fullmatch(term)
                if not m:
                    return None, (
                        f"FIX: cron_expr {field} field {term!r} is not valid standard cron. "
                        "A step must be */step or a-b/step."
                    )
                start, end, step = int(m.group(1)), int(m.group(2)), int(m.group(3))
        else:
            step = 1
            if term == "*":
                start, end = lo, hi
            else:
                m = CRON_RANGE_RE.fullmatch(term)
                if m:
                    start, end = int(m.group(1)), int(m.group(2))
                elif term.isdigit():
                    start = end = int(term)
                else:
                    return None, (
                        f"FIX: cron_expr {field} field {term!r} is not valid standard cron. "
                        "Use digits only with *, /, -, and commas."
                    )
        if start < lo or end > hi or start > end:
            return None, (
                f"FIX: cron_expr {field} field {text!r} is outside the allowed range {lo}-{hi}."
            )
        values.update(range(start, end + 1, step))
    if not values:
        return None, f"FIX: cron_expr {field} field {text!r} selects no values."
    return frozenset(values), None


def parse_cron(expr: str) -> tuple[dict[str, Any] | None, str | None]:
    parts = expr.split()
    if len(parts) != 5:
        return None, (
            "FIX: cron_expr must have exactly 5 fields: minute hour day-of-month month "
            "day-of-week, like */15 * * * *."
        )
    parsed: dict[str, Any] = {
        "expr": " ".join(parts),
        "minute_src": parts[0],
        "hour_src": parts[1],
        "dom_src": parts[2],
        "month_src": parts[3],
        "dow_src": parts[4],
    }
    for index, key in enumerate(("minutes", "hours", "doms", "months", "dows")):
        values, err = _field_values(parts[index], index, expr)
        if err:
            return None, err
        parsed[key] = sorted(values)
    parsed["dows"] = sorted({0 if value == 7 else value for value in parsed["dows"]})
    return parsed, None


def _day_matches(day: date, parsed: dict[str, Any]) -> bool:
    if day.month not in parsed["months"]:
        return False
    dom_match = day.day in parsed["doms"]
    dow_match = (day.weekday() + 1) % 7 in parsed["dows"]
    dom_star = parsed["dom_src"] == "*"
    dow_star = parsed["dow_src"] == "*"
    if dom_star and dow_star:
        return True
    if dom_star:
        return dow_match
    if dow_star:
        return dom_match
    return dom_match or dow_match


def next_runs(
    parsed: dict[str, Any], now: datetime, count: int
) -> tuple[list[datetime] | None, str | None]:
    runs: list[datetime] = []
    day = now.date()
    try:
        last_day = day + timedelta(days=MAX_LOOKAHEAD_DAYS)
    except OverflowError:
        last_day = date.max
    while day <= last_day:
        if _day_matches(day, parsed):
            for hour in parsed["hours"]:
                for minute in parsed["minutes"]:
                    stamp = datetime(
                        day.year,
                        day.month,
                        day.day,
                        hour,
                        minute,
                        tzinfo=timezone.utc,
                    )
                    if stamp > now:
                        runs.append(stamp)
                        if len(runs) == count:
                            return runs, None
        try:
            day = day + timedelta(days=1)
        except OverflowError:
            break
    return None, (
        "FIX: cron_expr never fires within 12 years of now_utc. "
        "Check the day-of-month and month fields."
    )


def _format_stamp(stamp: datetime) -> str:
    return (
        f"{stamp.year:04d}-{stamp.month:02d}-{stamp.day:02d}"
        f"T{stamp.hour:02d}:{stamp.minute:02d}:{stamp.second:02d}Z"
    )


def _ranges(values: list[int]) -> str:
    """Compress sorted integers into 1-3,5 style text."""
    chunks: list[str] = []
    start = prev = values[0]
    for value in values[1:]:
        if value == prev + 1:
            prev = value
            continue
        chunks.append(str(start) if start == prev else f"{start}-{prev}")
        start = prev = value
    chunks.append(str(start) if start == prev else f"{start}-{prev}")
    return ",".join(chunks)


def _uniform_step(values: list[int]) -> int | None:
    if len(values) < 3:
        return None
    step = values[1] - values[0]
    if step < 2:
        return None
    if all(right - left == step for left, right in zip(values, values[1:])):
        return step
    return None


def _time_desc(parsed: dict[str, Any]) -> str:
    minutes = parsed["minutes"]
    hours = parsed["hours"]
    minute_src = parsed["minute_src"]
    hour_src = parsed["hour_src"]
    if minute_src == "*" and hour_src == "*":
        return "every minute"
    if minute_src == "*":
        return f"every minute during hours {_ranges(hours)} UTC"
    step = CRON_STEP_RE.fullmatch(minute_src)
    if step and hour_src == "*":
        value = int(step.group(1))
        return "every minute" if value == 1 else f"every {value} minutes"
    if len(minutes) == 1 and hour_src == "*":
        return f"every hour at :{minutes[0]:02d}"
    if len(minutes) == 1 and len(hours) == 1:
        return f"at {hours[0]:02d}:{minutes[0]:02d} UTC"
    if len(minutes) == 1 and len(hours) > 1:
        step = _uniform_step(hours)
        if step is not None:
            return f"every {step} hours at :{minutes[0]:02d}"
        return f"hourly at :{minutes[0]:02d} during hours {_ranges(hours)} UTC"
    if hour_src == "*":
        return f"every hour at minutes {_ranges(minutes)}"
    return f"at minutes {_ranges(minutes)} past hours {_ranges(hours)} UTC"


def _day_desc(parsed: dict[str, Any]) -> str:
    doms = parsed["doms"]
    months = parsed["months"]
    dows = parsed["dows"]
    if parsed["dom_src"] == "*" and parsed["dow_src"] == "*":
        return "every day"
    if parsed["dom_src"] == "*":
        if set(dows) == {1, 2, 3, 4, 5}:
            return "on weekdays"
        if set(dows) == {0, 6}:
            return "on weekends"
        if len(dows) == 1:
            return f"on {DAY_NAMES[dows[0]]}"
        return "on " + ", ".join(DAY_NAMES[value] for value in dows)
    if parsed["dow_src"] == "*":
        if len(doms) == 1 and len(months) == 1:
            return f"on {MONTH_NAMES[months[0] - 1]} {doms[0]}"
        if len(doms) == 1:
            return f"on day {doms[0]}"
        if len(months) == 1:
            return f"on days {_ranges(doms)} of {MONTH_NAMES[months[0] - 1]}"
        return f"on days {_ranges(doms)} of months {_ranges(months)}"
    return (
        f"on day-of-month {parsed['dom_src']} and weekday {parsed['dow_src']}"
    )


def cadence_summary(parsed: dict[str, Any]) -> str:
    time_text = _time_desc(parsed)
    day_text = _day_desc(parsed)
    doms = parsed["doms"]
    months = parsed["months"]
    dows = parsed["dows"]
    if day_text == "every day":
        if time_text == "every minute":
            return time_text
        if time_text.startswith("every hour at "):
            return "hourly" + time_text[len("every hour") :]
        if time_text.startswith("hourly at "):
            return time_text
        if time_text.startswith("every "):
            return time_text
        return f"daily {time_text}"
    if time_text.startswith("at ") and day_text.startswith("on "):
        if parsed["dom_src"] == "*" and len(dows) == 1:
            return f"weekly {day_text} {time_text}"
        if parsed["dow_src"] == "*" and len(doms) == 1:
            if set(months) == {1, 4, 7, 10}:
                return f"quarterly on day {doms[0]} {time_text}"
            if len(months) == 1:
                return f"yearly {day_text} {time_text}"
            if parsed["month_src"] == "*":
                return f"monthly on day {doms[0]} {time_text}"
        return f"{time_text} {day_text}"
    return f"{time_text} {day_text}"


def _age_hours(now: datetime, last: datetime) -> float:
    delta = now - last
    seconds = delta.days * 86400 + delta.seconds
    hundredths = (seconds + 18) // 36
    return hundredths / 100.0


def _audit(
    now: datetime, last: datetime | None, max_age_hours: float, exit_code: int
) -> dict[str, Any]:
    never = last is None
    age = None if never else _age_hours(now, last)
    failed = exit_code != 0
    breached = never or (age is not None and age > max_age_hours)
    if (
        never
        or (age is not None and age > max_age_hours * 2)
        or (breached and failed)
    ):
        status = "critical"
    elif breached or failed:
        status = "warning"
    else:
        status = "healthy"
    return {
        "age_hours": age,
        "rpo_breached": breached,
        "last_run_failed": failed,
        "status": status,
    }


def _render_card(data: dict[str, Any]) -> tuple[str | None, list[str]]:
    fixes: list[str] = []

    job_id_raw = data["job_id"]
    job_id = None
    if not isinstance(job_id_raw, str):
        fixes.append("FIX: job_id must be the job name copied from the brief.")
    else:
        job_id = job_id_raw.strip()
        if not job_id:
            fixes.append("FIX: job_id must be the job name copied from the brief.")
        elif len(job_id) > MAX_JOB_ID_CHARS:
            fixes.append(
                f"FIX: job_id is too long (max {MAX_JOB_ID_CHARS} characters)."
            )
        elif any(ch in job_id for ch in "\r\n\t"):
            fixes.append("FIX: job_id must be one line with no tabs or newlines.")

    cron_raw = data["cron_expr"]
    cron_expr = None
    if not isinstance(cron_raw, str):
        fixes.append(
            "FIX: cron_expr must be the 5-field cron expression copied from the brief."
        )
    else:
        cron_expr = " ".join(cron_raw.split())
        if not cron_expr:
            fixes.append(
                "FIX: cron_expr must be the 5-field cron expression copied from the brief."
            )
            cron_expr = None

    now, err = _parse_stamp(data["now_utc"], "now_utc")
    if err:
        fixes.append(err)

    last: datetime | None = None
    last_raw = data["last_success_utc"]
    if not isinstance(last_raw, str):
        fixes.append(
            'FIX: last_success_utc must be an ISO UTC timestamp, or "" when the job never succeeded.'
        )
    elif last_raw.strip() == "":
        last = None
    else:
        last, err = _parse_stamp(last_raw, "last_success_utc")
        if err:
            fixes.append(err)
    if last is not None and now is not None and last > now:
        fixes.append("FIX: last_success_utc is after now_utc. A success cannot be in the future.")

    max_age, err = _parse_number(data["max_age_hours"], "max_age_hours")
    if err:
        fixes.append(err)

    next_count = DEFAULT_NEXT_COUNT
    if "next_count" in data:
        next_count, err = _parse_whole(data["next_count"], "next_count")
        if err:
            fixes.append(err)
        elif not MIN_NEXT_COUNT <= next_count <= MAX_NEXT_COUNT:
            fixes.append(
                f"FIX: next_count must be a whole number from {MIN_NEXT_COUNT} to {MAX_NEXT_COUNT}."
            )
            next_count = None

    exit_code = DEFAULT_EXIT_CODE
    if "exit_code" in data:
        exit_code, err = _parse_whole(data["exit_code"], "exit_code")
        if err:
            fixes.append(err)

    parsed = None
    if cron_expr is not None:
        parsed, err = parse_cron(cron_expr)
        if err:
            fixes.append(err)

    runs: list[datetime] | None = None
    if parsed is not None and now is not None and next_count is not None:
        runs, err = next_runs(parsed, now, next_count)
        if err:
            fixes.append(err)

    if (
        fixes
        or job_id is None
        or cron_expr is None
        or now is None
        or max_age is None
        or next_count is None
        or exit_code is None
        or parsed is None
        or runs is None
    ):
        return None, fixes

    audit = _audit(now, last, max_age, exit_code)
    rendered = {
        "job_id": job_id,
        "cron_expr": cron_expr,
        "status": audit["status"],
        "rpo_breached": audit["rpo_breached"],
        "last_run_failed": audit["last_run_failed"],
        "age_hours": audit["age_hours"],
        "next_runs_utc": [_format_stamp(stamp) for stamp in runs],
        "cadence_summary": cadence_summary(parsed),
    }
    return json.dumps(rendered, ensure_ascii=False), []


def render_card_json(raw_text: str) -> tuple[str | None, list[str]]:
    raw = raw_text.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with keys: "
            "job_id, cron_expr, now_utc, last_success_utc, max_age_hours, next_count, exit_code."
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
    missing = [key for key in CORE_KEYS if key not in keys]
    extra = sorted(keys - ALLOWED_KEYS)
    if missing:
        return None, [f"FIX: Missing required JSON keys: {', '.join(missing)}."]
    if extra:
        return None, [f"FIX: Remove unexpected JSON keys: {', '.join(extra)}."]
    return _render_card(data)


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
    rendered, fixes = render_card_json(raw)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
