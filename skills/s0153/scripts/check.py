#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ("lane", "total_cost", "cost_per_load")


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object."]
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys lane, total_cost, cost_per_load.")
    if not isinstance(obj.get("lane"), str):
        fixes.append("FIX: lane must be a string.")
    for k in ("total_cost", "cost_per_load"):
        v = obj.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            fixes.append(f"FIX: {k} must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if obj["lane"] != exp["lane"]:
        errors.append("FAIL: lane differs.")
    for k in ("total_cost", "cost_per_load"):
        if abs(float(obj[k]) - float(exp[k])) > 0.005:
            errors.append(f"FAIL: {k} differs.")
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
