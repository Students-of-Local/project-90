#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = ["policy_number", "change_needed", "change_type", "new_limit_usd",
        "new_deductible_usd", "new_annual_premium_usd", "premium_difference_usd"]
CHANGE_TYPES = {"coverage_increase", "coverage_decrease", "add_driver", "remove_driver",
                "address_change", "vehicle_change", "no_change"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:
        return None, f"FIX: Output is not valid JSON ({e}). Return one JSON object only."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict) or list(obj.keys()) != KEYS:
        fixes.append("FIX: Use exactly these keys in this order: " + ", ".join(KEYS) + ".")
        return fixes
    if obj["change_needed"] not in ("yes", "no"):
        fixes.append("FIX: change_needed must be yes or no.")
    if obj["change_type"] not in CHANGE_TYPES:
        fixes.append("FIX: change_type must be one of the listed enum values.")
    if (obj["change_needed"] == "no") != (obj["change_type"] == "no_change"):
        fixes.append("FIX: change_needed is no exactly when change_type is no_change.")
    for k in ("new_limit_usd", "new_deductible_usd"):
        if type(obj[k]) is not int:
            fixes.append(f"FIX: {k} must be a whole integer with no separators.")
    for k in ("new_annual_premium_usd", "premium_difference_usd"):
        if type(obj[k]) not in (int, float):
            fixes.append(f"FIX: {k} must be a number.")
    return fixes


def _same(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        if {type(a), type(b)} <= {int, float} and not isinstance(a, bool) and not isinstance(b, bool):
            pass
        else:
            return False
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, float) or isinstance(b, float):
        return math.isclose(float(a), float(b), rel_tol=0, abs_tol=0.005)
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        if not _same(obj[k], exp[k]):
            errors.append(f"FAIL: {k} expected {exp[k]!r} got {obj[k]!r}.")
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
