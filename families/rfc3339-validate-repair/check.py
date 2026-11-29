#!/usr/bin/env python3
"""Deterministic checker for rfc3339-validate-repair (RFC 3339 §5.6 ABNF + same-instant equality)."""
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

REQUIRED_INPUTS = ["raw_timestamp", "preserve_offset"]
# Strict RFC 3339 §5.6 date-time ABNF (uppercase T/Z preferred)
RFC3339_RE = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d+))?(Z|[+-]\d{2}:\d{2})$"
)


def parse_strict_rfc3339(s: str) -> dt.datetime | None:
    m = RFC3339_RE.match(s)
    if not m:
        return None
    off = m.group(8)
    if off != "Z":
        oh, om = int(off[1:3]), int(off[4:6])
        if oh > 23 or om > 59:
            return None
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    raw, errs = check_single_line_string(output)
    if errs or raw is None:
        return errs
    if parse_strict_rfc3339(raw) is None:
        return ["FIX: Output must be a strictly valid RFC 3339 §5.6 timestamp (YYYY-MM-DDTHH:MM:SS[.fff](Z|±HH:MM))."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    got_dt = parse_strict_rfc3339(output.strip())
    exp_dt = parse_strict_rfc3339(case["expected"])
    assert got_dt is not None and exp_dt is not None
    if got_dt != exp_dt:
        return [f"FAIL: Timestamp instant {output.strip()!r} does not equal expected instant {case['expected']!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
