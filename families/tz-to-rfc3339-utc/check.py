#!/usr/bin/env python3
"""Deterministic checker for tz-to-rfc3339-utc (RFC 3339 + IANA tzdata 2026f)."""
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

REQUIRED_INPUTS = ["local_datetime", "iana_zone"]
UTC_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    raw, errs = check_single_line_string(output)
    if errs or raw is None:
        return errs
    if not UTC_RE.match(raw):
        return ["FIX: Output must be RFC 3339 UTC timestamp YYYY-MM-DDTHH:MM:SSZ."]
    try:
        dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        return [f"FIX: Invalid UTC timestamp {raw!r}: {exc}."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    got = output.strip()
    exp = case["expected"]
    if got != exp:
        return [f"FAIL: Expected UTC timestamp {exp!r}, got {got!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
