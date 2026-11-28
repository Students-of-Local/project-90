#!/usr/bin/env python3
"""Deterministic checker for currency-minor-units (ISO 4217:2015 + SIX List One 2026-09-17)."""
from __future__ import annotations

import functools
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    DATA_DIR,
    check_json_object_keys,
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    make_classify,
    parse_abstain,
)

REQUIRED_INPUTS = ["amount_text", "currency_hint"]
ISO4217_PATH = DATA_DIR / "iso4217-minor-units.json"


@functools.lru_cache(maxsize=1)
def load_iso4217() -> dict[str, dict[str, Any]]:
    return json.loads(ISO4217_PATH.read_text(encoding="utf-8"))["currencies"]


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"currency", "minor_units"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    ccy = obj["currency"]
    mu = obj["minor_units"]
    table = load_iso4217()
    if not isinstance(ccy, str) or ccy not in table:
        fixes.append(f"FIX: 'currency' ({ccy!r}) must be a valid uppercase ISO 4217 alpha-3 code from List One.")
    if not isinstance(mu, int) or isinstance(mu, bool):
        fixes.append("FIX: 'minor_units' must be an exact integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"currency", "minor_units"})
    assert obj is not None
    if obj != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {obj!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
