#!/usr/bin/env python3
"""Deterministic two-layer checker for the datetime-normalize Project 90 skill.

Layer 1 (`runtime`): case-blind verification of the RFC 3339 shape only (regex, calendar
validity, numeric offset range, single line, no fences or prose).
Layer 2 (`grade`):   runs Layer 1 plus an exact string comparison against case["expected"].
stdlib only; no network, no subprocess, no timezone database needed at check time.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

RFC3339_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$")
EXAMPLE = "2035-06-14T11:20:00+00:00"


def _offset_minutes(text: str) -> int:
    sign = 1 if text[19] == "+" else -1
    return sign * (int(text[20:22]) * 60 + int(text[23:25]))


def _validate_shape(text: str) -> list[str]:
    fixes: list[str] = []
    if not RFC3339_RE.fullmatch(text):
        if text.endswith("Z"):
            fixes.append(
                f"FIX: Write the UTC offset as +00:00, not the letter Z. Example: {EXAMPLE}."
            )
        elif " " in text and "T" not in text:
            fixes.append(
                f"FIX: Join the date and time with a capital T and add a numeric offset. Example: {EXAMPLE}."
            )
        elif "." in text:
            fixes.append(
                "FIX: Remove fractional seconds; the seconds field must be exactly two digits, usually 00."
            )
        else:
            fixes.append(
                "FIX: Output exactly one RFC 3339 timestamp: YYYY-MM-DDTHH:MM:SS followed by a "
                f"numeric offset like -05:00 or +09:00. Example: {EXAMPLE}."
            )
        return fixes

    try:
        datetime.strptime(text, "%Y-%m-%dT%H:%M:%S%z")
    except ValueError:
        fixes.append(
            "FIX: The date or clock time is not a real calendar moment. "
            "Check the month, day (including leap years), hour 00-23, minute 00-59, second 00-59."
        )
        return fixes

    sign = text[19]
    hh = int(text[20:22])
    mm = int(text[23:25])
    if mm > 59 or hh > 14:
        fixes.append(
            "FIX: The UTC offset must be within -12:00 to +14:00, with minutes 00-59."
        )
    elif sign == "-" and _offset_minutes(text) < -12 * 60:
        fixes.append("FIX: The UTC offset must be within -12:00 to +14:00.")
    elif _offset_minutes(text) > 14 * 60:
        fixes.append("FIX: The UTC offset must be within -12:00 to +14:00.")
    elif text.endswith("-00:00"):
        fixes.append("FIX: Write UTC as +00:00, not -00:00.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    """Case-blind runtime check: verify the output shape and RFC 3339 validity only."""
    fixes: list[str] = []
    stripped = output.strip()
    if not stripped:
        return [
            f"FIX: Output is empty. Output one RFC 3339 timestamp such as {EXAMPLE}."
        ]

    if "```" in output:
        fixes.append(
            "FIX: Remove the markdown code fence. Output only the plain timestamp line."
        )
        return fixes

    if len(stripped.splitlines()) > 1:
        fixes.append("FIX: Output must be a single line containing only the timestamp.")
        return fixes

    if stripped[:1] in {'"', "'", "`"} or stripped[-1:] in {'"', "'", "`"}:
        fixes.append(
            "FIX: Remove the surrounding quotes or backticks; output the bare timestamp."
        )
        return fixes

    if re.search(r"\b(?:on|at|the|date|time|is|utc|gmt|local)\b", stripped, re.I):
        fixes.append(
            "FIX: Remove all words. Output only the timestamp, for example "
            + EXAMPLE
            + "."
        )
        return fixes

    return _validate_shape(stripped)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input", ""), output)
    expected = str(case.get("expected", "")).strip()
    if not expected:
        return errors + ["FAIL: case has no expected value to grade against."]
    actual = output.strip()
    if actual != expected:
        errors.append(f"FAIL: expected {expected!r}, got {actual!r}")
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
        check_runtime(case.get("input", ""), output)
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
