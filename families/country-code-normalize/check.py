#!/usr/bin/env python3
"""Deterministic checker for country-code-normalize (ISO 3166-1:2020 via pycountry==26.2.16)."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import pycountry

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

REQUIRED_INPUTS = ["country_text", "standard"]
A2_RE = re.compile(r"^[A-Z]{2}$")
A3_RE = re.compile(r"^[A-Z]{3}$")
NUM_RE = re.compile(r"^\d{3}$")


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"alpha2", "alpha3", "numeric"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    a2, a3, num = obj["alpha2"], obj["alpha3"], obj["numeric"]
    if not isinstance(a2, str) or not A2_RE.match(a2):
        fixes.append("FIX: 'alpha2' must be an uppercase 2-letter ISO 3166-1 code.")
    if not isinstance(a3, str) or not A3_RE.match(a3):
        fixes.append("FIX: 'alpha3' must be an uppercase 3-letter ISO 3166-1 code.")
    if not isinstance(num, str) or not NUM_RE.match(num):
        fixes.append("FIX: 'numeric' must be a 3-digit zero-padded string.")
    if not fixes:
        c = pycountry.countries.get(alpha_2=a2)
        if c is None:
            fixes.append(f"FIX: Unknown ISO 3166-1 alpha2 code {a2!r}.")
        elif c.alpha_3 != a3 or c.numeric != num:
            fixes.append(f"FIX: Inconsistent ISO 3166-1 triple for {a2}: expected ({c.alpha_2}, {c.alpha_3}, {c.numeric}).")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"alpha2", "alpha3", "numeric"})
    assert obj is not None
    if obj != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {obj!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
