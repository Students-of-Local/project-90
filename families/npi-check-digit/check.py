#!/usr/bin/env python3
"""Deterministic checker for npi-check-digit (CMS NPI Check Digit spec, Jan 23 2004)."""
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

REQUIRED_INPUTS = ["npi_text", "input_kind"]
NPI_RE = re.compile(r"^[12]\d{9}$")


def npi_check_digit(base9: str) -> str:
    """CMS Luhn check digit with 80840 prefix (constant 24)."""
    total = 24
    for idx, ch in enumerate(reversed(base9)):
        d = int(ch)
        if idx % 2 == 0:
            d *= 2
            total += (d // 10) + (d % 10)
        else:
            total += d
    return str((10 - (total % 10)) % 10)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"npi", "valid"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    npi = obj["npi"]
    if not isinstance(npi, str) or not NPI_RE.match(npi):
        fixes.append("FIX: 'npi' must be a 10-digit string starting with 1 or 2.")
    if not isinstance(obj["valid"], bool):
        fixes.append("FIX: 'valid' must be a JSON boolean.")
    if not fixes and npi_check_digit(npi[:9]) != npi[9]:
        fixes.append(f"FIX: 'npi' check digit is invalid (expected {npi_check_digit(npi[:9])}).")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"npi", "valid"})
    assert obj is not None
    if obj != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {obj!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
