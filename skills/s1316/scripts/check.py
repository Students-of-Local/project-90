#!/usr/bin/env python3
"""Two-layer checker for s1316."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object with no fences or prose."]
    for key in ("vehicle", "parts_needed", "parts_total", "work_steps"):
        if key not in obj:
            fixes.append(f"FIX: Missing key `{key}`.")
    if isinstance(obj.get("parts_needed"), list):
        for i, row in enumerate(obj["parts_needed"]):
            if not isinstance(row, dict):
                fixes.append(f"FIX: parts_needed[{i}] must be an object.")
                continue
            if row.get("status") not in ("in_stock", "order_required"):
                fixes.append(f"FIX: parts_needed[{i}].status must be in_stock or order_required.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if obj.get("vehicle") != exp["vehicle"]:
        errors.append("FAIL: vehicle mismatch.")
    if not isinstance(obj.get("parts_total"), (int, float)) or isinstance(obj.get("parts_total"), bool):
        errors.append("FAIL: parts_total must be a number.")
    elif abs(float(obj["parts_total"]) - float(exp["parts_total"])) >= 0.005:
        errors.append("FAIL: parts_total mismatch.")
    if obj.get("work_steps") != exp["work_steps"]:
        errors.append("FAIL: work_steps mismatch.")
    if obj.get("parts_needed") != exp["parts_needed"]:
        errors.append("FAIL: parts_needed mismatch.")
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
