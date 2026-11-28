#!/usr/bin/env python3
"""Deterministic checker for iban-normalize-validate (ISO 13616-1:2020 + SWIFT IBAN Registry via schwifty)."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import schwifty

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

REQUIRED_INPUTS = ["iban_text", "format_mode"]
ELECTRONIC_RE = re.compile(r"^[A-Z]{2}\d{2}[A-Z0-9]{10,30}$")
COUNTRY_RE = re.compile(r"^[A-Z]{2}$")


def iban_mod97_ok(compact: str) -> bool:
    if not ELECTRONIC_RE.match(compact):
        return False
    rearranged = compact[4:] + compact[:4]
    expanded = "".join(str(ord(c) - 55) if c.isalpha() else c for c in rearranged)
    return int(expanded) % 97 == 1


def validate_iban_strict(raw: str) -> dict[str, Any]:
    compact = re.sub(r"[\s\-]+", "", raw).upper()
    country = compact[:2] if len(compact) >= 2 and compact[:2].isalpha() else ""
    valid = False
    if iban_mod97_ok(compact):
        try:
            ib = schwifty.IBAN(compact, allow_invalid=False)
            valid = bool(ib.is_valid)
        except Exception:
            valid = False
    return {"iban": compact, "country": country, "valid": valid}


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"iban", "country", "valid"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    if not isinstance(obj["iban"], str) or not ELECTRONIC_RE.match(obj["iban"]):
        fixes.append("FIX: 'iban' must be uppercase electronic format without spaces.")
    if not isinstance(obj["country"], str) or not COUNTRY_RE.match(obj["country"]):
        fixes.append("FIX: 'country' must be uppercase ISO 3166-1 alpha-2 code.")
    if not isinstance(obj["valid"], bool):
        fixes.append("FIX: 'valid' must be a JSON boolean.")
    if not fixes and obj["iban"][:2] != obj["country"]:
        fixes.append("FIX: 'country' must match the first two letters of 'iban'.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"iban", "country", "valid"})
    assert obj is not None
    if obj != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {obj!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
