#!/usr/bin/env python3
"""Deterministic checker for e164-phone-normalize (ITU-T E.164 02/26; phonenumbers==9.0.44)."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import phonenumbers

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

REQUIRED_INPUTS = ["number", "country"]
E164_RE = re.compile(r"^\+[1-9]\d{6,14}$")


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    raw, errs = check_single_line_string(output)
    if errs or raw is None:
        return errs
    if not E164_RE.match(raw):
        return ["FIX: Output must be a strict E.164 number '+CCNNN...' (no spaces/hyphens, <=15 digits)."]
    try:
        parsed = phonenumbers.parse(raw, None)
        if not phonenumbers.is_valid_number(parsed):
            return [f"FIX: E.164 number {raw!r} is not valid per libphonenumber metadata."]
    except Exception as exc:
        return [f"FIX: Invalid E.164 number {raw!r}: {exc}."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    got = output.strip()
    if got != case["expected"]:
        return [f"FAIL: Expected E.164 {case['expected']!r}, got {got!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
