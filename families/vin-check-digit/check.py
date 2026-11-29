#!/usr/bin/env python3
"""Deterministic checker for vin-check-digit (49 CFR §565.15; ISO 3779:2009)."""
from __future__ import annotations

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

REQUIRED_INPUTS = ["vin", "region"]
TRANSLIT = {
    "A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6, "G": 7, "H": 8,
    "J": 1, "K": 2, "L": 3, "M": 4, "N": 5, "P": 7, "R": 9,
    "S": 2, "T": 3, "U": 4, "V": 5, "W": 6, "X": 7, "Y": 8, "Z": 9,
    **{str(d): d for d in range(10)},
}
WEIGHTS = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2]
VALID_CD = set("0123456789X")


def vin_compute_check_digit(vin: str) -> str | None:
    s = vin.strip().upper()
    if len(s) != 17:
        return None
    if any(ch not in TRANSLIT for ch in s):
        return None
    total = sum(TRANSLIT[ch] * w for ch, w in zip(s, WEIGHTS))
    rem = total % 11
    return "X" if rem == 10 else str(rem)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"valid_check_digit", "computed_check_digit"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    if not isinstance(obj["valid_check_digit"], bool):
        fixes.append("FIX: 'valid_check_digit' must be a JSON boolean.")
    cd = obj["computed_check_digit"]
    if cd is not None and (not isinstance(cd, str) or len(cd) != 1 or cd not in VALID_CD):
        fixes.append("FIX: 'computed_check_digit' must be '0'-'9', 'X', or null (when VIN has invalid chars/length).")
    if cd is None and obj["valid_check_digit"] is True:
        fixes.append("FIX: 'valid_check_digit' cannot be true when 'computed_check_digit' is null.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"valid_check_digit", "computed_check_digit"})
    assert obj is not None
    if obj != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {obj!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
