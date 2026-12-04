#!/usr/bin/env python3
"""Two-layer checker for s0124 (accounting method review).

check_runtime: sees only input and output; returns FIX: lines.
check_grade: runtime checks plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = [
    "taxpayer",
    "three_year_receipts_total",
    "limit_test",
    "governing_provision",
    "method_appropriate",
    "finding",
]
ENUMS = {
    "limit_test": ["at_or_under_limit", "over_limit"],
    "governing_provision": ["IRC 446", "IRC 448", "IRC 471"],
    "method_appropriate": ["appropriate", "not_appropriate"],
    "finding": ["compliant", "wrong_method", "unapproved_change"],
}


def _parse(output: Any):
    if not isinstance(output, str):
        return None, ["FIX: Output must be text holding one JSON object."]
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty."]
    try:
        obj = json.loads(text)
    except Exception:
        return None, ["FIX: Output must be exactly one JSON object, no ``` fences, no extra text."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object with the 6 required keys."]
    return obj, []


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float):
        return v == v and v not in (float("inf"), float("-inf")) and v == int(v)
    return False


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Remove unknown key '{k}'.")
    if fixes:
        return fixes

    if not isinstance(obj["taxpayer"], str) or not obj["taxpayer"]:
        fixes.append("FIX: taxpayer must be the name as a non-empty string.")
    else:
        src = case_input if isinstance(case_input, str) else json.dumps(case_input)
        if obj["taxpayer"] not in src:
            fixes.append("FIX: taxpayer must be copied exactly from the input, same capitalization.")
    total = obj["three_year_receipts_total"]
    if not _is_int(total):
        fixes.append("FIX: three_year_receipts_total must be a whole number with no quotes, commas or $.")
    elif total < 0:
        fixes.append("FIX: three_year_receipts_total cannot be negative.")
    for k, allowed in ENUMS.items():
        v = obj[k]
        if not isinstance(v, str) or v not in allowed:
            fixes.append(f"FIX: {k} must be exactly one of {allowed}.")
    if fixes:
        return fixes

    over = obj["limit_test"] == "over_limit"
    prov = obj["governing_provision"]
    if prov in ("IRC 448", "IRC 471") and not over:
        fixes.append("FIX: IRC 448 and IRC 471 apply only when limit_test is over_limit; otherwise use IRC 446.")
    if over and prov == "IRC 446" and False:
        pass
    fnd = obj["finding"]
    ma = obj["method_appropriate"]
    if ma == "not_appropriate" and fnd != "wrong_method":
        fixes.append("FIX: when method_appropriate is not_appropriate, finding must be wrong_method.")
    if ma == "appropriate" and fnd == "wrong_method":
        fixes.append("FIX: finding wrong_method needs method_appropriate not_appropriate.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case.get("input"), output))
    obj, perr = _parse(output)
    if obj is None:
        return errors or perr
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            expected = None
    if not isinstance(expected, dict):
        errors.append("FAIL: case has no expected answer.")
        return errors
    for k in expected:
        if k not in obj:
            errors.append(f"FAIL: missing {k}.")
            continue
        ev, ov = expected[k], obj[k]
        if isinstance(ev, bool):
            if not isinstance(ov, bool) or ov != ev:
                errors.append(f"FAIL: {k} should be {ev!r}.")
        elif isinstance(ev, int):
            if not _is_int(ov) or int(ov) != ev:
                errors.append(f"FAIL: {k} should be {ev}, got {ov!r}.")
        elif isinstance(ev, float):
            if isinstance(ov, bool) or not isinstance(ov, (int, float)) or abs(ov - ev) > 1e-9:
                errors.append(f"FAIL: {k} should be {ev}, got {ov!r}.")
        else:
            if not isinstance(ov, str) or ov != ev:
                errors.append(f"FAIL: {k} should be {ev!r}, got {ov!r}.")
    for k in obj:
        if k not in expected:
            errors.append(f"FAIL: unexpected key {k}.")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = check_runtime(case["input"], output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
