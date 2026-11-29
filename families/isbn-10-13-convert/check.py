#!/usr/bin/env python3
"""Deterministic checker for isbn-10-13-convert (ISO 2108:2017)."""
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

REQUIRED_INPUTS = ["isbn_text", "output_mode"]
ISBN13_RE = re.compile(r"^(978|979)\d{10}$")
ISBN10_RE = re.compile(r"^\d{9}[\dX]$")


def isbn10_check_digit(body9: str) -> str:
    total = sum(int(ch) * (10 - i) for i, ch in enumerate(body9))
    rem = (11 - (total % 11)) % 11
    return "X" if rem == 10 else str(rem)


def isbn13_check_digit(body12: str) -> str:
    total = sum(int(ch) * (1 if i % 2 == 0 else 3) for i, ch in enumerate(body12))
    return str((10 - (total % 10)) % 10)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"isbn13", "isbn10", "valid"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    if not isinstance(obj["valid"], bool):
        fixes.append("FIX: 'valid' must be a JSON boolean.")
    i13, i10 = obj["isbn13"], obj["isbn10"]
    if i13 is not None:
        if not isinstance(i13, str) or not ISBN13_RE.match(i13):
            fixes.append("FIX: 'isbn13' must be an unhyphenated 13-digit 978/979 ISBN or null.")
        elif isbn13_check_digit(i13[:12]) != i13[12]:
            fixes.append("FIX: 'isbn13' has an invalid mod-10 check digit.")
    if i10 is not None:
        if not isinstance(i10, str) or not ISBN10_RE.match(i10):
            fixes.append("FIX: 'isbn10' must be an unhyphenated 10-char ISBN (digits + optional uppercase X) or null.")
        elif isbn10_check_digit(i10[:9]) != i10[9]:
            fixes.append("FIX: 'isbn10' has an invalid mod-11 check digit.")
    if not fixes and obj["valid"]:
        if i13 is None:
            fixes.append("FIX: Valid ISBN must include 'isbn13'.")
        elif i13.startswith("979") and i10 is not None:
            fixes.append("FIX: 979-prefix ISBN-13 has no ISBN-10 equivalent ('isbn10' must be null).")
        elif i13.startswith("978") and (i10 is None or i10[:9] != i13[3:12]):
            fixes.append("FIX: 978-prefix ISBN-13 must include matching 'isbn10'.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"isbn13", "isbn10", "valid"})
    assert obj is not None
    if obj != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {obj!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
