#!/usr/bin/env python3
"""Deterministic checker for http-date-imf-fixdate (RFC 9110 §5.6.7)."""
from __future__ import annotations

import email.utils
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

REQUIRED_INPUTS = ["local_timestamp", "utc_offset"]
IMF_RE = re.compile(
    r"^(Mon|Tue|Wed|Thu|Fri|Sat|Sun), (\d{2}) "
    r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) "
    r"(\d{4}) (\d{2}):(\d{2}):(\d{2}) GMT$"
)
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    raw, errs = check_single_line_string(output)
    if errs or raw is None:
        return errs
    if not IMF_RE.match(raw):
        return ["FIX: Output must match RFC 9110 §5.6.7 IMF-fixdate (e.g. 'Sun, 06 Nov 1994 08:49:37 GMT')."]
    try:
        parsed = email.utils.parsedate_to_datetime(raw)
    except Exception as exc:
        return [f"FIX: Invalid IMF-fixdate {raw!r}: {exc}."]
    reformatted = (
        f"{DAYS[parsed.weekday()]}, {parsed.day:02d} {MONTHS[parsed.month - 1]} "
        f"{parsed.year:04d} {parsed.hour:02d}:{parsed.minute:02d}:{parsed.second:02d} GMT"
    )
    if reformatted != raw:
        return [f"FIX: Weekday or calendar date mismatch (expected {reformatted!r} for that date)."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    got = output.strip()
    exp = case["expected"]
    if got != exp:
        return [f"FAIL: Expected IMF-fixdate {exp!r}, got {got!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
