#!/usr/bin/env python3
"""Deterministic checker for iso-week-date (ISO 8601-1:2019 week dates)."""
from __future__ import annotations

import datetime as dt
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_sendback_runtime,
    check_single_line_string,
    checker_cli,
    grade_prefix,
    make_classify,
    parse_abstain,
)

REQUIRED_INPUTS = ["calendar_date", "date_order"]
WEEK_DATE_RE = re.compile(r"^(\d{4})-W(\d{2})-([1-7])$")


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    raw, errs = check_single_line_string(output)
    if errs or raw is None:
        return errs
    m = WEEK_DATE_RE.match(raw)
    if not m:
        return ["FIX: Output must match ISO 8601 week date YYYY-Www-D (e.g. 2026-W01-4)."]
    y, w, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        dt.date.fromisocalendar(y, w, d)
    except ValueError as exc:
        return [f"FIX: Invalid ISO week date {raw!r}: {exc}."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    got = output.strip()
    exp = case["expected"]
    if got != exp:
        return [f"FAIL: Expected ISO week date {exp!r}, got {got!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
