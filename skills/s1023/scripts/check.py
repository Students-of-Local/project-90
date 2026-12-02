#!/usr/bin/env python3
"""Two-layer checker for family s1023."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["customer", "order_ref", "department", "line_count", "total"]
DEPTS = {"merchandise_fulfillment", "materials_fulfillment"}


def _parse(output: str):
    try:
        return json.loads(output.strip())
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys customer, order_ref, department, line_count, total.")
    if obj.get("department") not in DEPTS:
        fixes.append("FIX: department must be merchandise_fulfillment or materials_fulfillment.")
    if not isinstance(obj.get("line_count"), int) or isinstance(obj.get("line_count"), bool):
        fixes.append("FIX: line_count must be an integer.")
    if not isinstance(obj.get("total"), (int, float)) or isinstance(obj.get("total"), bool):
        fixes.append("FIX: total must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = _parse(output)
    for k in KEYS:
        if k == "total":
            if abs(float(obj[k]) - float(exp[k])) > 0.005:
                errors.append(f"FAIL: total {obj[k]} != {exp[k]}")
        elif type(obj[k]) is not type(exp[k]) or obj[k] != exp[k]:
            errors.append(f"FAIL: {k} {obj[k]!r} != {exp[k]!r}")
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
