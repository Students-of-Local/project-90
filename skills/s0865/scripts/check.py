#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

UNITS = {"Animal Care Unit A", "Animal Care Unit B", "Research Colony North", "Research Colony South"}
INT_FIELDS = ("total_animals", "records_filed", "records_missing_signature")


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != {"unit", "total_animals", "records_filed", "records_missing_signature", "report_status"}:
        fixes.append("FIX: Output must have exactly the five required keys.")
    if obj.get("unit") not in UNITS:
        fixes.append("FIX: unit must be one of the listed care unit names, copied exactly.")
    for k in INT_FIELDS:
        v = obj.get(k)
        if type(v) is not int or v < 0:
            fixes.append(f"FIX: {k} must be a non-negative integer with no commas.")
    if obj.get("report_status") not in ("complete", "incomplete"):
        fixes.append("FIX: report_status must be 'complete' or 'incomplete'.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in ("unit", "report_status", *INT_FIELDS):
        if type(obj[k]) is not type(exp[k]) or obj[k] != exp[k]:
            errors.append(f"FAIL: {k} expected {exp[k]!r}, got {obj[k]!r}.")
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
