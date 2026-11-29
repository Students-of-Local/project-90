#!/usr/bin/env python3
"""Deterministic checker for isin-check-digit (ISO 6166:2021)."""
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

REQUIRED_INPUTS = ["isin_text", "input_kind"]
ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}\d$")


def isin_check_digit(body11: str) -> str:
    """ISO 6166 Luhn check digit over letter-expanded (A=10..Z=35) 11-char ISIN body."""
    expanded = "".join(str(ord(c) - 55) if c.isalpha() else c for c in body11.upper())
    total = 0
    for idx, ch in enumerate(reversed(expanded)):
        d = int(ch)
        if idx % 2 == 0:
            d *= 2
            if d > 9:
                d = (d // 10) + (d % 10)
        total += d
    return str((10 - (total % 10)) % 10)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"isin", "valid"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    isin = obj["isin"]
    if not isinstance(isin, str) or not ISIN_RE.match(isin):
        fixes.append("FIX: 'isin' must be a 12-char uppercase ISO 6166 ISIN (2 letters + 9 alnum + 1 digit).")
    if not isinstance(obj["valid"], bool):
        fixes.append("FIX: 'valid' must be a JSON boolean.")
    if not fixes:
        calc = isin_check_digit(isin[:11])
        if isin[11] != calc:
            fixes.append(f"FIX: 'isin' check digit is invalid (expected {calc}).")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"isin", "valid"})
    assert obj is not None
    if obj != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {obj!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
