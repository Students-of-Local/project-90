#!/usr/bin/env python3
"""Deterministic checker for ndc-10-to-11 (FDA National Drug Code 10-digit to 11-digit 5-4-2)."""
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

REQUIRED_INPUTS = ["hyphenated_ndc10", "output_format"]
NDC11_RE = re.compile(r"^\d{5}-\d{4}-\d{2}$")


def convert_ndc10_to_11(ndc10: str) -> str:
    parts = ndc10.strip().split("-")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise ValueError(f"Invalid hyphenated 10-digit NDC: {ndc10!r}")
    lens = tuple(len(p) for p in parts)
    if lens == (4, 4, 2):
        return f"0{parts[0]}-{parts[1]}-{parts[2]}"
    if lens == (5, 3, 2):
        return f"{parts[0]}-0{parts[1]}-{parts[2]}"
    if lens == (5, 4, 1):
        return f"{parts[0]}-{parts[1]}-0{parts[2]}"
    raise ValueError(f"Unsupported NDC segmentation {lens}")


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    raw, errs = check_single_line_string(output)
    if errs or raw is None:
        return errs
    if not NDC11_RE.match(raw):
        return ["FIX: Output must be an 11-digit 5-4-2 NDC string (NNNNN-NNNN-NN)."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    got = output.strip()
    if got != case["expected"]:
        return [f"FAIL: Expected 11-digit NDC {case['expected']!r}, got {got!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
