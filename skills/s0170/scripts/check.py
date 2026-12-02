#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _num_eq(a: Any, b: Any) -> bool:
    if type(a) is bool or type(b) is bool:
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) < 1e-6


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        fixes.append("FIX: Output is empty.")
        return fixes
    try:
        obj = json.loads(output)
    except json.JSONDecodeError:
        fixes.append("FIX: Output must be a single JSON object.")
        return fixes
    if not isinstance(obj, dict):
        fixes.append("FIX: Output must be a JSON object.")
        return fixes
    for key in ("period", "objectives", "budget_planned", "budget_actual", "variance_percent"):
        if key not in obj:
            fixes.append(f"FIX: Missing key {key}.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if not isinstance(obj.get("period"), str) or obj["period"] != exp["period"]:
        errors.append("FAIL: period mismatch.")
    if not isinstance(obj.get("objectives"), list) or len(obj["objectives"]) != len(exp["objectives"]):
        errors.append("FAIL: objectives length mismatch.")
    else:
        for got, want in zip(obj["objectives"], exp["objectives"]):
            if not isinstance(got, dict):
                errors.append("FAIL: objective not an object.")
                continue
            if got.get("name") != want["name"]:
                errors.append("FAIL: objective name mismatch.")
            if not _num_eq(got.get("target"), want["target"]):
                errors.append("FAIL: target mismatch.")
            if not _num_eq(got.get("actual"), want["actual"]):
                errors.append("FAIL: actual mismatch.")
            if got.get("status") != want["status"]:
                errors.append("FAIL: status mismatch.")
    for key in ("budget_planned", "budget_actual", "variance_percent"):
        if not _num_eq(obj.get(key), exp[key]):
            errors.append(f"FAIL: {key} mismatch.")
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
