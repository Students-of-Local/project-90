#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FIELDS = ["customer_class", "billable_thousand_gallons", "base_charge", "usage_charge", "sewer_service_charge", "capacity_fee"]
NUM = ["billable_thousand_gallons", "base_charge", "usage_charge", "sewer_service_charge", "capacity_fee"]

def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:
        return None, f"FIX: Output is not valid JSON ({e})."

def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in FIELDS:
        if k not in obj:
            fixes.append(f"FIX: Missing field '{k}'.")
    for k in NUM:
        if k in obj and (isinstance(obj[k], bool) or not isinstance(obj[k], (int, float))):
            fixes.append(f"FIX: '{k}' must be a number.")
    if obj.get("customer_class") not in ("residential", "commercial", "industrial"):
        fixes.append("FIX: customer_class must be residential, commercial, or industrial.")
    return fixes

def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if set(obj.keys()) != set(FIELDS):
        errors.append("FAIL: Unexpected or missing keys.")
    if obj["customer_class"] != exp["customer_class"] or type(obj["customer_class"]) is not str:
        errors.append("FAIL: customer_class mismatch.")
    for k in NUM:
        ev = float(exp[k])
        tol = 0.005 + 1e-9
        if abs(float(obj[k]) - ev) > tol:
            errors.append(f"FAIL: {k} expected {ev}, got {obj[k]}.")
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
