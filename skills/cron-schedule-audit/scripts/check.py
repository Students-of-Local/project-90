#!/usr/bin/env python3
"""Deterministic two-layer checker for the cron-schedule-audit Project 90 skill.

Layer 1 (`runtime`): sees the ops brief and the candidate health report. It proves the
artifact is well formed and internally consistent: exact key set, strict types, valid
5-field cron, sorted future fire times, the exact next N runs of that cron after now_utc,
snapshot age, RPO breach, last-run failure, and the critical/warning/healthy status rules.
Layer 2 (`grade`): runs Layer 1, then compares every field against case["expected"] exactly.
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
    "status",
    "rpo_breached",
    "last_run_failed",
    "age_hours",
    "next_runs_utc",
    "cadence_summary",
)
ALLOWED_KEYS = set(REQUIRED_KEYS)
DEFAULT_NEXT_COUNT = 3
DEFAULT_EXIT_CODE = 0
MAX_LOOKAHEAD_DAYS = 366 * 12 + 3
MAX_SUMMARY_CHARS = 160

STAMP_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})Z$")
BRIEF_NUMBER_RE = re.compile(r"^[+]?(\d+)(?:\.(\d+))?$")
CRON_STEP_RE = re.compile(r"^\*/(\d+)$")
CRON_RANGE_STEP_RE = re.compile(r"^(\d+)-(\d+)/(\d+)$")
CRON_RANGE_RE = re.compile(r"^(\d+)-(\d+)$")
_FENCE = "`" * 3

FIELD_NAMES = ("minute", "hour", "day-of-month", "month", "day-of-week")
FIELD_BOUNDS = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))
NEVER_WORDS = {"never", "none", "n/a", "na", "no", "never succeeded", "never run", "-"}


def _parse_json_strict(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. The renderer must emit one raw JSON object."
        ]
    if _FENCE in raw:
        return None, [
            "FIX: Remove markdown code fences. Emit ONLY the raw JSON object."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be a single JSON object with no prose before or after it."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Emit strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object."]
    return data, []


def _parse_stamp_text(text: str) -> datetime | None:
    m = STAMP_RE.fullmatch(text.strip())
    if not m:
        return None
    try:
        return datetime(
            int(m.group(1)),
            int(m.group(2)),
            int(m.group(3)),
            int(m.group(4)),
            int(m.group(5)),
            int(m.group(6)),
            tzinfo=timezone.utc,
        )
    except ValueError:
        return None


def _norm_key(key: str) -> str:
    key = re.sub(r"\([^)]*\)", "", key).strip().lower()
    return re.sub(r"\s+", " ", key)


def _brief_value(text: str, names: tuple[str, ...]) -> str | None:
    wanted = {_norm_key(name) for name in names}
    for line in text.splitlines():
        key, sep, value = line.partition(":")
        if not sep:
            continue
        if _norm_key(key) in wanted:
            return value.strip()
    return None


def _brief_fields(text: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    job = _brief_value(text, ("job id", "job", "job name", "job identifier"))
    if job:
        out["job_id"] = job.strip().strip('"').strip("'")
    cron = _brief_value(
        text, ("cron", "cron expression", "cron schedule", "schedule")
    )
    if cron:
        out["cron_expr"] = " ".join(cron.split())
    now_text = _brief_value(text, ("now", "current time", "audit time"))
    if now_text:
        now = _parse_stamp_text(now_text)
        if now is not None:
            out["now"] = now
    last_text = _brief_value(
        text,
        (
            "last success",
            "last successful run",
            "last success time",
            "last backup",
        ),
    )
    if last_text is not None:
        if last_text.strip().lower().rstrip(".") in NEVER_WORDS or not last_text.strip():
            out["last"] = None
        else:
            last = _parse_stamp_text(last_text)
            if last is not None:
                out["last"] = last
    max_age_text = _brief_value(
        text, ("max age hours", "max age", "rpo hours", "max age hr")
    )
    if max_age_text:
        m = BRIEF_NUMBER_RE.fullmatch(max_age_text.replace(",", "").strip())
        if m:
            out["max_age_hours"] = float(max_age_text.replace(",", "").strip())
    count_text = _brief_value(text, ("next count", "next runs", "run count"))
    if count_text:
        m = BRIEF_NUMBER_RE.fullmatch(count_text.strip())
        if m and m.group(2) is None:
            out["next_count"] = int(m.group(1))
    exit_text = _brief_value(text, ("exit code", "last exit code", "last code"))
    if exit_text:
        m = BRIEF_NUMBER_RE.fullmatch(exit_text.strip())
        if m and m.group(2) is None:
            out["exit_code"] = int(m.group(1))
        elif re.fullmatch(r"-\d+", exit_text.strip()):
            out["exit_code"] = int(exit_text.strip())
    return out


def _field_values(
    text: str, index: int
) -> tuple[frozenset[int] | None, str | None]:
    field = FIELD_NAMES[index]
    lo, hi = FIELD_BOUNDS[index]
    values: set[int] = set()
    for term in text.split(","):
        if not term:
            return None, f"FIX: cron_expr {field} field has an empty list item."
        if "/" in term:
            parts = term.split("/")
            if len(parts) != 2 or not parts[1].isdigit() or int(parts[1]) < 1:
                return None, f"FIX: cron_expr {field} field {term!r} is not valid standard cron."
            step = int(parts[1])
            base = parts[0]
            if base == "*":
                start, end = lo, hi
            else:
                m = CRON_RANGE_STEP_RE.fullmatch(term)
                if not m:
                    return None, f"FIX: cron_expr {field} field {term!r} is not valid standard cron."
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
                    return None, f"FIX: cron_expr {field} field {term!r} is not valid standard cron."
        if start < lo or end > hi or start > end:
            return None, (
                f"FIX: cron_expr {field} field {text!r} is outside the allowed range {lo}-{hi}."
            )
        values.update(range(start, end + 1, step))
    if not values:
        return None, f"FIX: cron_expr {field} field {text!r} selects no values."
    return frozenset(values), None


def _parse_cron(expr: str) -> tuple[dict[str, Any] | None, list[str]]:
    parts = expr.split()
    if len(parts) != 5:
        return None, [
            "FIX: cron_expr must have exactly 5 fields: minute hour day-of-month month day-of-week."
        ]
    parsed: dict[str, Any] = {
        "dom_src": parts[2],
        "dow_src": parts[4],
    }
    for index, key in enumerate(("minutes", "hours", "doms", "months", "dows")):
        values, err = _field_values(parts[index], index)
        if err:
            return None, [err]
        parsed[key] = sorted(values)
    parsed["dows"] = sorted({0 if value == 7 else value for value in parsed["dows"]})
    return parsed, []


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


def _next_runs(
    parsed: dict[str, Any], now: datetime, count: int
) -> list[datetime] | None:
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
                            return runs
        try:
            day = day + timedelta(days=1)
        except OverflowError:
            break
    return None


def _format_stamp(stamp: datetime) -> str:
    return (
        f"{stamp.year:04d}-{stamp.month:02d}-{stamp.day:02d}"
        f"T{stamp.hour:02d}:{stamp.minute:02d}:{stamp.second:02d}Z"
    )


def _age_hours(now: datetime, last: datetime) -> float:
    delta = now - last
    seconds = delta.days * 86400 + delta.seconds
    hundredths = (seconds + 18) // 36
    return hundredths / 100.0


def _expected_audit(fields: dict[str, Any]) -> dict[str, Any] | None:
    now = fields.get("now")
    if now is None or "max_age_hours" not in fields:
        return None
    if "last" not in fields:
        return None
    last = fields["last"]
    exit_code = fields.get("exit_code", DEFAULT_EXIT_CODE)
    never = last is None
    age = None if never else _age_hours(now, last)
    failed = exit_code != 0
    breached = never or (age is not None and age > fields["max_age_hours"])
    if (
        never
        or (age is not None and age > fields["max_age_hours"] * 2)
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


def check_runtime(input_text: str, output: str) -> list[str]:
    data, fixes = _parse_json_strict(output)
    if data is None:
        return fixes

    keys = set(data.keys())
    missing = [key for key in REQUIRED_KEYS if key not in keys]
    extra = sorted(keys - ALLOWED_KEYS)
    if missing:
        fixes.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected top-level keys: {', '.join(extra)}.")
    if missing or extra:
        return fixes

    job_id = data["job_id"]
    cron_expr = data["cron_expr"]
    status = data["status"]
    breached = data["rpo_breached"]
    failed = data["last_run_failed"]
    age = data["age_hours"]
    runs = data["next_runs_utc"]
    summary = data["cadence_summary"]

    if not isinstance(job_id, str) or not job_id.strip():
        fixes.append("FIX: job_id must be a non-empty string copied from the brief.")
    elif job_id != job_id.strip() or "\n" in job_id or "\t" in job_id:
        fixes.append("FIX: job_id must be one line with no leading or trailing spaces.")

    if not isinstance(cron_expr, str) or not cron_expr.strip():
        fixes.append(
            "FIX: cron_expr must be the 5-field cron expression copied from the brief."
        )
        return fixes

    if not isinstance(status, str) or status not in {"healthy", "warning", "critical"}:
        fixes.append("FIX: status must be the computed health status value.")

    if not isinstance(breached, bool):
        fixes.append("FIX: rpo_breached must be a JSON boolean.")
    if not isinstance(failed, bool):
        fixes.append("FIX: last_run_failed must be a JSON boolean.")

    if age is not None:
        age_ok = (
            not isinstance(age, bool)
            and isinstance(age, (int, float))
        )
        if age_ok:
            try:
                age_ok = math.isfinite(float(age)) and float(age) >= 0
            except OverflowError:
                age_ok = False
        if not age_ok:
            fixes.append(
                "FIX: age_hours must be a number of hours when a success exists, or empty when none does."
            )

    if not isinstance(summary, str) or not summary.strip():
        fixes.append("FIX: cadence_summary must be a non-empty English schedule phrase.")
    elif "\n" in summary or len(summary) > MAX_SUMMARY_CHARS:
        fixes.append(
            f"FIX: cadence_summary must be one line of at most {MAX_SUMMARY_CHARS} characters."
        )

    parsed, cron_fixes = _parse_cron(cron_expr.strip())
    if cron_fixes:
        fixes.extend(cron_fixes)
        return fixes

    fields = _brief_fields(input_text)
    if "cron_expr" in fields and fields["cron_expr"] != " ".join(cron_expr.split()):
        fixes.append("FIX: cron_expr must match the cron expression in the brief.")
    if "job_id" in fields and isinstance(job_id, str) and job_id.strip() != fields["job_id"]:
        fixes.append("FIX: job_id must match the Job ID in the brief.")

    if not isinstance(runs, list):
        fixes.append("FIX: next_runs_utc must be a JSON list of ISO UTC timestamps.")
        return fixes
    count = fields.get("next_count", DEFAULT_NEXT_COUNT)
    if len(runs) != count:
        fixes.append(f"FIX: next_runs_utc must hold exactly {count} timestamps.")
    parsed_runs: list[datetime] = []
    for item in runs:
        stamp = _parse_stamp_text(item) if isinstance(item, str) else None
        if stamp is None:
            fixes.append(
                "FIX: every next_runs_utc entry must be an ISO UTC timestamp like YYYY-MM-DDTHH:MM:SSZ."
            )
            break
        parsed_runs.append(stamp)
    else:
        if any(right <= left for left, right in zip(parsed_runs, parsed_runs[1:])):
            fixes.append("FIX: next_runs_utc must be sorted in strictly increasing order.")
        now = fields.get("now")
        if now is not None and any(stamp <= now for stamp in parsed_runs):
            fixes.append("FIX: every next_runs_utc entry must be strictly after now_utc.")
        expected_runs = _next_runs(parsed, now, count) if now is not None else None
        if expected_runs is not None:
            if [_format_stamp(stamp) for stamp in expected_runs] != runs:
                fixes.append(
                    f"FIX: next_runs_utc is not the exact next {count} fires of cron_expr after now_utc."
                )

    expected = _expected_audit(fields)
    if expected is not None:
        if expected["age_hours"] is None:
            if age is not None:
                fixes.append(
                    "FIX: age_hours must be empty when last_success_utc is empty."
                )
        elif age is None:
            fixes.append(
                "FIX: age_hours must be the hours since last_success_utc when a success exists."
            )
        elif abs(float(age) - expected["age_hours"]) > 1e-9:
            fixes.append(
                "FIX: age_hours does not match the time since last_success_utc at now_utc."
            )
        if breached is not expected["rpo_breached"]:
            fixes.append(
                "FIX: rpo_breached does not match the age and max_age_hours rule."
            )
        if failed is not expected["last_run_failed"]:
            fixes.append(
                "FIX: last_run_failed does not agree with the exit code."
            )
        if status != expected["status"]:
            fixes.append(
                "FIX: status does not follow the audit rules for this age, RPO, and exit code."
            )
    elif failed is True and fields.get("exit_code") == 0:
        fixes.append("FIX: last_run_failed does not agree with the exit code.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    data = json.loads(output.strip())
    exp = case["expected"]
    for field in REQUIRED_KEYS:
        if field not in exp:
            errors.append(f"FAIL: expected card is missing {field}.")
        elif field == "age_hours":
            if exp[field] is None:
                if data[field] is not None:
                    errors.append("FAIL: age_hours does not match the expected audit.")
            elif data[field] is None or abs(float(data[field]) - float(exp[field])) > 1e-9:
                errors.append("FAIL: age_hours does not match the expected audit.")
        elif data.get(field) != exp[field]:
            errors.append(f"FAIL: {field} does not match the expected audit.")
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
