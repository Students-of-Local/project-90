#!/usr/bin/env python3
"""Two-layer checker for s0898 evidence submission summary."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["case_number", "recipient_type", "submission_date", "item_count", "items"]
RECIPIENTS = {"supervisor", "crime_lab", "court_official"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:
        return None, f"FIX: Output is not valid JSON ({e})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in REQUIRED:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    if set(obj) - set(REQUIRED):
        fixes.append("FIX: Remove keys not in the required set.")
    if obj.get("recipient_type") not in RECIPIENTS:
        fixes.append("FIX: recipient_type must be supervisor, crime_lab or court_official.")
    items = obj.get("items")
    if isinstance(items, list):
        if type(obj.get("item_count")) is not int or obj.get("item_count") != len(items):
            fixes.append("FIX: item_count must equal the number of items.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in REQUIRED:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: {k} has wrong JSON type.")
        elif obj[k] != exp[k]:
            errors.append(f"FAIL: {k} differs from expected.")
    if isinstance(obj.get("items"), list) and obj["items"] != exp["items"]:
        errors.append("FAIL: items differ from expected.")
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
