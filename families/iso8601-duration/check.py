#!/usr/bin/env python3
"""Deterministic checker for iso8601-duration (ISO 8601-1:2019 / RFC 3339 Appendix A)."""
from __future__ import annotations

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

REQUIRED_INPUTS = ["duration_text", "unit_policy"]
WEEK_RE = re.compile(r"^P(\d+)W$")
DATETIME_RE = re.compile(
    r"^P(?:(?P<Y>\d+)Y)?(?:(?P<M>\d+)M)?(?:(?P<D>\d+)D)?"
    r"(?:T(?:(?P<H>\d+)H)?(?:(?P<Min>\d+)M)?(?:(?P<S>\d+)S)?)?$"
)


def parse_canonical_duration(s: str) -> tuple[tuple[int, int, int, int, int, int, int] | None, str | None]:
    """Parse canonical ISO 8601 duration (no zero components except PT0S, no leading zeros)."""
    mw = WEEK_RE.match(s)
    if mw:
        w_str = mw.group(1)
        if len(w_str) > 1 and w_str.startswith("0"):
            return None, "FIX: Leading zeros are not allowed in duration components."
        w = int(w_str)
        if w == 0:
            return None, "FIX: Omit zero components (use PT0S only for zero duration)."
        return (0, 0, w, 0, 0, 0, 0), None

    md = DATETIME_RE.match(s)
    if not md or s == "P" or s.endswith("T"):
        return None, "FIX: Invalid ISO 8601 / RFC 3339 duration syntax."
    groups = md.groupdict()
    present = {k: v for k, v in groups.items() if v is not None}
    if not present:
        return None, "FIX: Duration must contain at least one component."
    for k, v in present.items():
        if len(v) > 1 and v.startswith("0"):
            return None, f"FIX: Leading zero in component {k}."
        if int(v) == 0 and s != "PT0S":
            return None, f"FIX: Omit zero component {k} in canonical form."
    vals = tuple(int(groups[k]) if groups[k] is not None else 0 for k in ("Y", "M", "D", "H", "Min", "S"))
    y, mo, d, h, mi, sec = vals
    if sec >= 60 or mi >= 60 or h >= 24:
        return None, "FIX: Normalize time units to largest units (S<60, M<60, H<24)."
    return (y, mo, 0, d, h, mi, sec), None


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    raw, errs = check_single_line_string(output)
    if errs or raw is None:
        return errs
    _, err = parse_canonical_duration(raw)
    if err:
        return [err]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    got_raw = output.strip()
    got_tup, _ = parse_canonical_duration(got_raw)
    exp_raw = case["expected"]
    exp_tup, _ = parse_canonical_duration(exp_raw)
    if got_tup != exp_tup or got_raw != exp_raw:
        return [f"FAIL: Expected canonical duration {exp_raw!r}, got {got_raw!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
