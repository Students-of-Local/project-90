#!/usr/bin/env python3
"""Deterministic two-layer checker for the schedule-sla-calc Project 90 skill.

Layer 1 (`runtime`): inspects ONLY case["input"] and the rendered canonical JSON. It proves
the artifact is well formed and internally consistent: exact key set, real ISO dates,
day_of_week recomputed from result_date, a valid operation phrase in schedule, correct
direction against anchor_date, and label/anchor grounded in the source notice.
Layer 2 (`grade`): runs Layer 1, then compares every field against case["expected"] exactly.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

REQUIRED_KEYS = ("label", "anchor_date", "result_date", "schedule", "day_of_week")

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
SCHEDULE_SIMPLE_RE = re.compile(
    r"^(add|subtract) (\d+) (days?|business days?|months?)$"
)
SCHEDULE_RECURRING_RE = re.compile(r"^every (\d+) days? x(\d+)$")
LABEL_MAX_CHARS = 60

MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

_FENCE = "`" * 3


def _safe_iso(year: int, month: int, day: int) -> str | None:
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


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


def _source_dates(input_text: str) -> set[str]:
    """Every calendar date written in the notice, as ISO strings (ISO, month-name, MDY)."""
    found: set[str] = set()
    for m in re.finditer(r"(?<!\d)(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?!\d)", input_text):
        iso = _safe_iso(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if iso:
            found.add(iso)
    for m in re.finditer(
        r"\b([A-Za-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", input_text
    ):
        month = MONTHS.get(m.group(1).lower())
        if month is not None:
            iso = _safe_iso(int(m.group(3)), month, int(m.group(2)))
            if iso:
                found.add(iso)
    for m in re.finditer(
        r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\.?,?\s+(\d{4})\b", input_text
    ):
        month = MONTHS.get(m.group(2).lower())
        if month is not None:
            iso = _safe_iso(int(m.group(3)), month, int(m.group(1)))
            if iso:
                found.add(iso)
    for m in re.finditer(r"(?<!\d)(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)", input_text):
        first, second, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        for month, day in ((first, second), (second, first)):
            iso = _safe_iso(year, month, day)
            if iso:
                found.add(iso)
    return found


def _norm_label(text: str) -> str:
    return re.sub(r"\s+", "", text).lower()


def check_runtime(input_text: str, output: str) -> list[str]:
    data, fixes = _parse_json_strict(output)
    if data is None:
        return fixes

    keys = set(data.keys())
    missing = [key for key in REQUIRED_KEYS if key not in keys]
    extra = sorted(keys - set(REQUIRED_KEYS))
    if missing:
        fixes.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected top-level keys: {', '.join(extra)}.")
    if missing or extra:
        return fixes

    label = data["label"]
    anchor_text = data["anchor_date"]
    result_text = data["result_date"]
    schedule = data["schedule"]
    weekday = data["day_of_week"]

    if not isinstance(label, str) or not label.strip():
        fixes.append(
            "FIX: label must be a non-empty string copied from the notice reference code."
        )
    else:
        if label != label.strip() or "  " in label:
            fixes.append(
                "FIX: label must not have leading, trailing, or repeated spaces."
            )
        if len(label.strip()) > LABEL_MAX_CHARS:
            fixes.append(
                f"FIX: label is too long (max {LABEL_MAX_CHARS} characters); copy only the reference code."
            )
        norm_label = _norm_label(label)
        if norm_label and norm_label not in _norm_label(input_text):
            fixes.append(
                f"FIX: label {label!r} does not appear in the notice. Copy the exact reference code."
            )

    anchor: date | None = None
    if not isinstance(anchor_text, str) or not ISO_DATE_RE.match(anchor_text):
        fixes.append(f"FIX: anchor_date must be ISO YYYY-MM-DD, got {anchor_text!r}.")
    else:
        anchor = _to_date(anchor_text)
        if anchor is None:
            fixes.append(
                f"FIX: anchor_date {anchor_text!r} is not a real calendar date."
            )
        elif anchor_text not in _source_dates(input_text):
            fixes.append(
                f"FIX: anchor_date {anchor_text!r} is not a date printed in the notice. "
                "Use the start date the notice itself gives."
            )

    result: date | None = None
    if not isinstance(result_text, str) or not ISO_DATE_RE.match(result_text):
        fixes.append(f"FIX: result_date must be ISO YYYY-MM-DD, got {result_text!r}.")
    else:
        result = _to_date(result_text)
        if result is None:
            fixes.append(
                f"FIX: result_date {result_text!r} is not a real calendar date."
            )

    if _looks_like_year(anchor_text) and _looks_like_year(result_text):
        if abs(int(result_text[:4]) - int(anchor_text[:4])) > 40:
            fixes.append(
                "FIX: result_date is more than 40 years from anchor_date; recheck the operation and amount."
            )

    if not isinstance(weekday, str):
        fixes.append(f"FIX: day_of_week must be a weekday name, got {weekday!r}.")
    elif result is not None and weekday != WEEKDAY_NAMES[result.weekday()]:
        fixes.append(
            f"FIX: day_of_week {weekday!r} does not match result_date {result.isoformat()} "
            f"({WEEKDAY_NAMES[result.weekday()]}). day_of_week is the weekday of result_date."
        )

    if not isinstance(schedule, str) or not schedule.strip():
        fixes.append(
            "FIX: schedule must be the deterministic operation phrase the renderer emits."
        )
    else:
        simple = SCHEDULE_SIMPLE_RE.match(schedule)
        recurring = SCHEDULE_RECURRING_RE.match(schedule)
        if simple is None and recurring is None:
            fixes.append(
                "FIX: schedule must be add or subtract with a whole number and a unit "
                f"(days, business days, months), or the repeated every-N-days form with a count. Got {schedule!r}."
            )
        elif anchor is not None and result is not None:
            if simple is not None:
                verb, amount_text = simple.group(1), simple.group(2)
                amount = int(amount_text)
                if verb == "add" and amount > 0 and result <= anchor:
                    fixes.append(
                        "FIX: schedule says add but result_date is not after anchor_date."
                    )
                if verb == "subtract" and amount > 0 and result >= anchor:
                    fixes.append(
                        "FIX: schedule says subtract but result_date is not before anchor_date."
                    )
            else:
                if int(recurring.group(1)) < 1 or int(recurring.group(2)) < 1:
                    fixes.append(
                        "FIX: recurring schedule needs a positive day interval and count."
                    )
                elif result <= anchor:
                    fixes.append("FIX: a repeated schedule must end after anchor_date.")

    return fixes


def _to_date(iso_text: str) -> date | None:
    m = ISO_DATE_RE.match(iso_text)
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _looks_like_year(text: Any) -> bool:
    return isinstance(text, str) and bool(re.match(r"^\d{4}-\d{2}-\d{2}$", text))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    data = json.loads(output.strip())
    exp = case["expected"]

    if "label" in exp:
        got = _norm_label(str(data["label"]))
        want = _norm_label(str(exp["label"]))
        if got != want:
            errors.append(f"FAIL: label={data['label']!r} expected {exp['label']!r}")

    for field in ("anchor_date", "result_date", "schedule", "day_of_week"):
        if field in exp and data[field] != exp[field]:
            errors.append(f"FAIL: {field}={data[field]!r} expected {exp[field]!r}")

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
