#!/usr/bin/env python3
"""Deterministic checker for lei-validate-extract (ISO 17442-1:2020; ISO/IEC 7064 MOD 97-10)."""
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

REQUIRED_INPUTS = ["counterparty_text", "validation_mode"]
LEI_RE = re.compile(r"^[A-Z0-9]{18}\d{2}$")


def lei_mod97_valid(lei: str) -> bool:
    if not LEI_RE.match(lei):
        return False
    expanded = "".join(str(ord(c) - 55) if c.isalpha() else c for c in lei)
    return int(expanded) % 97 == 1


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"lei", "valid"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    if not isinstance(obj["lei"], str) or not LEI_RE.match(obj["lei"]):
        fixes.append("FIX: 'lei' must be a 20-character uppercase alphanumeric LEI ending in 2 digits.")
    if not isinstance(obj["valid"], bool):
        fixes.append("FIX: 'valid' must be a JSON boolean.")
    if not fixes and lei_mod97_valid(obj["lei"]) != obj["valid"]:
        fixes.append("FIX: 'valid' disagrees with ISO/IEC 7064 MOD 97-10 check on 'lei'.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"lei", "valid"})
    assert obj is not None
    if obj != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {obj!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
