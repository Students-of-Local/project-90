#!/usr/bin/env python3
"""Deterministic two-layer checker for skill s0086."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ["property", "total_collected", "total_expenditures", "net_funds"]


def _parse(output: str):
    try:
        return json.loads(output.strip())
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys property, total_collected, total_expenditures, net_funds.")
    for k in ("total_collected", "total_expenditures", "net_funds"):
        v = obj.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            fixes.append(f"FIX: {k} must be a number.")
    if not isinstance(obj.get("property"), str):
        fixes.append("FIX: property must be a string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if obj["property"] != exp["property"]:
        errors.append("FAIL: property mismatch.")
    for k in ("total_collected", "total_expenditures", "net_funds"):
        if type(obj[k]) is not type(exp[k]) and not (isinstance(obj[k], (int, float)) and isinstance(exp[k], (int, float))):
            errors.append(f"FAIL: {k} wrong type.")
        elif abs(float(obj[k]) - float(exp[k])) > 0.005:
            errors.append(f"FAIL: {k} value mismatch.")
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
