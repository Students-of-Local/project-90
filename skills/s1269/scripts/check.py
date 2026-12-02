#!/usr/bin/env python3
"""Deterministic checker for s1269 policy change review."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FIELDS = {"coverage_limit", "deductible", "named_insured", "address", "beneficiary", "vehicle", "other"}
EFFECTS = {"premium_increase", "premium_decrease", "coverage_expanded", "coverage_reduced", "no_premium_change"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg})."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, errs = _parse(output)
    if errs:
        return errs
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    fixes: list[str] = []
    if set(obj.keys()) != {"change_needed", "changes"}:
        fixes.append("FIX: Output must have exactly the keys change_needed and changes.")
    if obj.get("change_needed") not in ("yes", "no"):
        fixes.append("FIX: change_needed must be \"yes\" or \"no\".")
    if not isinstance(obj.get("changes"), list):
        fixes.append("FIX: changes must be an array.")
        return fixes
    for i, item in enumerate(obj["changes"]):
        if not isinstance(item, dict) or set(item.keys()) != {"field", "old_value", "new_value", "effect"}:
            fixes.append(f"FIX: changes[{i}] must have exactly field, old_value, new_value, effect.")
            continue
        if item["field"] not in FIELDS:
            fixes.append(f"FIX: changes[{i}].field is not an allowed value.")
        if item["effect"] not in EFFECTS:
            fixes.append(f"FIX: changes[{i}].effect is not an allowed value.")
        if not isinstance(item["old_value"], str) or not isinstance(item["new_value"], str):
            fixes.append(f"FIX: changes[{i}] old_value and new_value must be strings.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj != exp:
        errors.append("FAIL: Output does not match expected answer.")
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
