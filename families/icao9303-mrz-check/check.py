"""Deterministic checker for icao9303-mrz-check (ICAO Doc 9303 Part 3/4/5, 8th ed. 2021)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_json_object_keys,
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    make_classify,
)

REQUIRED_INPUTS = ["format", "mrz_lines"]

_WEIGHTS = (7, 3, 1)


def icao_char_value(ch: str) -> int:
    if ch == "<":
        return 0
    if "0" <= ch <= "9":
        return ord(ch) - ord("0")
    if "A" <= ch <= "Z":
        return ord(ch) - ord("A") + 10
    raise ValueError(f"Invalid MRZ character: {ch!r}")


def icao_check_digit(field: str) -> str:
    """Compute ICAO Doc 9303 Part 3 §4.9 mod-10 check digit with 7-3-1 weighting."""
    total = sum(icao_char_value(ch) * _WEIGHTS[i % 3] for i, ch in enumerate(field))
    return str(total % 10)


def check_runtime(case_input: Any, output: str) -> list[str]:
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs

    req = {
        "format",
        "issuing_state",
        "surname",
        "given_names",
        "document_number",
        "nationality",
        "birth_date",
        "sex",
        "expiry_date",
        "checks",
        "all_valid",
    }
    val, errs = check_json_object_keys(output, req)
    if errs or val is None:
        return errs

    fixes: list[str] = []
    if val["format"] not in {"TD1", "TD3"}:
        fixes.append("FIX: 'format' must be 'TD1' or 'TD3'.")
    if not isinstance(val["all_valid"], bool):
        fixes.append("FIX: 'all_valid' must be a boolean.")
    for k in ("issuing_state", "surname", "given_names", "document_number", "nationality", "birth_date", "sex", "expiry_date"):
        if not isinstance(val[k], str):
            fixes.append(f"FIX: '{k}' must be a string.")
    checks = val["checks"]
    if not isinstance(checks, dict):
        fixes.append("FIX: 'checks' must be a JSON object.")
    else:
        want_keys = (
            {"document_number", "birth_date", "expiry_date", "optional_data", "composite"}
            if val["format"] == "TD3"
            else {"document_number", "birth_date", "expiry_date", "composite"}
        )
        if set(checks.keys()) != want_keys:
            fixes.append(f"FIX: 'checks' keys must be {sorted(want_keys)} for {val['format']}.")
        elif not all(isinstance(v, bool) for v in checks.values()):
            fixes.append("FIX: All values in 'checks' must be booleans.")
        elif isinstance(val["all_valid"], bool) and val["all_valid"] != all(checks.values()):
            fixes.append("FIX: 'all_valid' must equal logical AND of all entries in 'checks'.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs

    got = json.loads(output.strip())
    exp = case["expected"]
    if got != exp:
        return [f"FAIL: Expected {exp!r}, got {got!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
