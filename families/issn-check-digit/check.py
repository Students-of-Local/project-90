#!/usr/bin/env python3
"""Deterministic checker for issn-check-digit (ISO 3297:2022 Annex A)."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_json_object_keys,
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    make_classify,
    parse_abstain,
)

REQUIRED_INPUTS = ["issn_text", "normalize_format"]
ISSN_RE = re.compile(r"^\d{4}-\d{3}[\dX]$")


def issn_check_digit(body7: str) -> str:
    total = sum(int(ch) * (8 - i) for i, ch in enumerate(body7))
    rem = total % 11
    if rem == 0:
        return "0"
    cd = 11 - rem
    return "X" if cd == 10 else str(cd)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"issn", "valid", "check_digit"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    issn = obj["issn"]
    cd = obj["check_digit"]
    if not isinstance(issn, str) or not ISSN_RE.match(issn):
        fixes.append("FIX: 'issn' must match NNNN-NNNC (with uppercase X if 10).")
    if not isinstance(obj["valid"], bool):
        fixes.append("FIX: 'valid' must be a JSON boolean.")
    if not isinstance(cd, str) or cd not in "0123456789X" or len(cd) != 1:
        fixes.append("FIX: 'check_digit' must be a single character '0'-'9' or 'X'.")
    if not fixes:
        digits7 = issn.replace("-", "")[:7]
        calc = issn_check_digit(digits7)
        if calc != cd or issn[-1] != calc:
            fixes.append(f"FIX: 'issn' check digit inconsistent (expected {calc}).")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"issn", "valid", "check_digit"})
    assert obj is not None
    if obj != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {obj!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
