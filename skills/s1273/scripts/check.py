#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

NUM_KEYS = ["total_gross_wages", "taxable_wages", "employee_tax_withheld", "employer_tax_due", "total_tax_due"]
KEYS = ["employer_name", "quarter", *NUM_KEYS, "deposit_required"]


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
        return ["FIX: Output must be a single JSON object with no fences."]
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Keys must be exactly " + ", ".join(KEYS) + " in that order.")
    for k in NUM_KEYS:
        if k in obj and (type(obj[k]) not in (int, float)):
            fixes.append(f"FIX: {k} must be a JSON number.")
    if obj.get("quarter") not in ("Q1", "Q2", "Q3", "Q4"):
        fixes.append("FIX: quarter must be Q1, Q2, Q3 or Q4.")
    if obj.get("deposit_required") not in ("yes", "no"):
        fixes.append("FIX: deposit_required must be yes or no.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    exp = case["expected"]
    obj = _parse(output)
    if obj.get("employer_name") != exp["employer_name"]:
        errors.append("FAIL: employer_name differs.")
    if obj.get("quarter") != exp["quarter"]:
        errors.append("FAIL: quarter differs.")
    for k in NUM_KEYS:
        if abs(float(obj[k]) - float(exp[k])) > 0.005:
            errors.append(f"FAIL: {k} differs.")
    if obj.get("deposit_required") != exp["deposit_required"]:
        errors.append("FAIL: deposit_required differs.")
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
