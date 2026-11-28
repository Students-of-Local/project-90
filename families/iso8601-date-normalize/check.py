#!/usr/bin/env python3
"""Deterministic checker for iso8601-date-normalize (ISO 8601-1:2019 / RFC 3339 §5.6)."""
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

REQUIRED_INPUTS = ["date_text", "date_order"]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    raw, errs = check_single_line_string(output)
    if errs or raw is None:
        return errs
    if not DATE_RE.match(raw):
        return ["FIX: Output must be an exact ISO 8601 calendar date YYYY-MM-DD (no extra text)."]
    try:
        dt.date.fromisoformat(raw)
    except ValueError as exc:
        return [f"FIX: Invalid calendar date {raw!r}: {exc}."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    got = output.strip()
    exp = case["expected"]
    if got != exp:
        return [f"FAIL: Expected ISO date {exp!r}, got {got!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
