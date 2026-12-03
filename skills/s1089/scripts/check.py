#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["case_id", "problem_category", "changes_applied", "resolution_status"]
CATEGORIES = {"billing", "delivery", "account_access", "product_defect"}
STATUSES = {"resolved", "not_resolved", "not_checked"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for key in REQUIRED:
        if key not in obj:
            fixes.append(f"FIX: Missing key {key}.")
    extra = set(obj) - set(REQUIRED)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    if obj.get("problem_category") not in CATEGORIES:
        fixes.append("FIX: problem_category must be one of the four enum values.")
    if obj.get("resolution_status") not in STATUSES:
        fixes.append("FIX: resolution_status must be resolved, not_resolved or not_checked.")
    ca = obj.get("changes_applied")
    if not (type(ca) is int and ca >= 0):
        fixes.append("FIX: changes_applied must be a non-negative integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for key in REQUIRED:
        ev, ov = exp[key], obj[key]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {key} has wrong type.")
        elif ev != ov:
            errors.append(f"FAIL: {key} expected {ev!r}, got {ov!r}.")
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
