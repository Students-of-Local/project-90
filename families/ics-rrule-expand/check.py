#!/usr/bin/env python3
"""Deterministic checker for ics-rrule-expand (RFC 5545 §3.3.10 RRULE via python-dateutil==4.0.0)."""
from __future__ import annotations

import datetime as dt
import re
import sys
from pathlib import Path
from typing import Any

from dateutil.rrule import rrulestr

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    make_classify,
    parse_abstain,
    parse_sendback,
    parse_strict_json,
)

REQUIRED_INPUTS = ["dtstart", "rrule", "count"]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def expand_rrule_dates(dtstart_iso: str, rrule_str: str, count: int) -> list[str]:
    start = dt.datetime.fromisoformat(dtstart_iso)
    rule = rrulestr(rrule_str, dtstart=start)
    out: list[str] = []
    for occ in rule:
        out.append(occ.date().isoformat())
        if len(out) >= count:
            break
    return out


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    if parse_sendback(output) is not None:
        return []
    val, err = parse_strict_json(output)
    if err:
        return [err]
    if not isinstance(val, list) or not val:
        return ["FIX: Output must be a non-empty JSON list of ISO dates 'YYYY-MM-DD'."]
    for idx, d in enumerate(val):
        if not isinstance(d, str) or not DATE_RE.match(d):
            return [f"FIX: Element {idx} ({d!r}) is not a valid ISO date YYYY-MM-DD."]
        try:
            dt.date.fromisoformat(d)
        except ValueError as exc:
            return [f"FIX: Element {idx} invalid date: {exc}."]
    if val != sorted(val):
        return ["FIX: Expanded RRULE occurrence dates must be in chronological order."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    val, _ = parse_strict_json(output)
    if val != case["expected"]:
        return [f"FAIL: Expected occurrences {case['expected']!r}, got {val!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
