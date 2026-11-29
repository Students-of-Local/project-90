#!/usr/bin/env python3
"""Deterministic checker for pan-luhn-validate-mask (ISO/IEC 7812-1:2017; PCI DSS v4.0.1 Req 3.4.1)."""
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

REQUIRED_INPUTS = ["card_text", "mask_policy"]
MASK_RE = re.compile(r"^\d{6}\*+\d{4}$")


def luhn_valid(digits: str) -> bool:
    if not digits.isdigit() or not (13 <= len(digits) <= 19):
        return False
    total = 0
    for idx, ch in enumerate(reversed(digits)):
        d = int(ch)
        if idx % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def mask_pan_first6_last4(digits: str) -> str:
    return f"{digits[:6]}{'*' * (len(digits) - 10)}{digits[-4:]}"


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"valid_luhn", "masked"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    if not isinstance(obj["valid_luhn"], bool):
        fixes.append("FIX: 'valid_luhn' must be a JSON boolean.")
    if not isinstance(obj["masked"], str) or not MASK_RE.match(obj["masked"]):
        fixes.append("FIX: 'masked' must be first6 + '*'s + last4 (e.g. '400000******1234').")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"valid_luhn", "masked"})
    assert obj is not None
    exp = case["expected"]
    if obj != exp:
        return [f"FAIL: Expected {exp!r}, got {obj!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
