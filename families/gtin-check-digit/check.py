#!/usr/bin/env python3
"""Deterministic checker for gtin-check-digit (GS1 General Specifications v26.0.0)."""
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

REQUIRED_INPUTS = ["barcode", "barcode_type"]
GTIN14_RE = re.compile(r"^\d{14}$")


def gs1_check_digit(body: str) -> int:
    """Compute GS1 mod-10 check digit for any GTIN body (weights 3,1 from rightmost body digit)."""
    total = 0
    for idx, ch in enumerate(reversed(body)):
        w = 3 if idx % 2 == 0 else 1
        total += int(ch) * w
    return (10 - (total % 10)) % 10


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"gtin14", "valid", "check_digit"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    g14 = obj["gtin14"]
    cd = obj["check_digit"]
    if not isinstance(g14, str) or not GTIN14_RE.match(g14):
        fixes.append("FIX: 'gtin14' must be a 14-digit string.")
    if not isinstance(obj["valid"], bool):
        fixes.append("FIX: 'valid' must be a JSON boolean.")
    if not isinstance(cd, int) or isinstance(cd, bool) or not (0 <= cd <= 9):
        fixes.append("FIX: 'check_digit' must be an integer 0..9.")
    if not fixes:
        calc = gs1_check_digit(g14[:-1])
        if calc != cd or int(g14[-1]) != calc:
            fixes.append(f"FIX: 'gtin14' check digit mismatch (computed {calc}).")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"gtin14", "valid", "check_digit"})
    assert obj is not None
    if obj != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {obj!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
