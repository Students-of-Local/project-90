from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    trimmed = output.strip()
    if not trimmed:
        fixes.append("FIX: Output is empty.")
        return fixes

    try:
        parsed = json.loads(trimmed)
    except Exception as exc:
        fixes.append(f"FIX: Output is not valid JSON: {exc}")
        return fixes

    if not isinstance(parsed, dict):
        fixes.append("FIX: Output must be a JSON object.")
        return fixes

    required_keys = [
        "log_id",
        "driver_name",
        "vehicle_id",
        "log_date",
        "total_miles_driven",
        "total_on_duty_hours",
        "total_driving_hours",
        "hours_of_service_status",
        "total_cargo_weight_lbs",
        "vehicle_weight_status",
        "hazardous_materials_status",
        "total_billed_amount",
        "billing_accuracy_status",
        "overall_compliance",
    ]
    for k in required_keys:
        if k not in parsed:
            fixes.append(f"FIX: Missing required field '{k}'.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    expected = case.get("expected")
    if expected is None:
        return errors

    parsed = json.loads(output.strip())

    # Check no extra keys
    for k in parsed:
        if k not in expected:
            errors.append(f"FAIL: Unexpected field '{k}'.")

    # Check strings
    for str_key in ["log_id", "driver_name", "vehicle_id", "log_date"]:
        if str_key in expected:
            if not isinstance(parsed.get(str_key), str):
                errors.append(f"FAIL: Field '{str_key}' must be a string.")
            elif parsed.get(str_key) != expected.get(str_key):
                errors.append(f"FAIL: Field '{str_key}' expected '{expected.get(str_key)}', got '{parsed.get(str_key)}'.")

    # Check date format
    log_date = parsed.get("log_date")
    if isinstance(log_date, str) and not re.match(r"^\d{4}-\d{2}-\d{2}$", log_date):
        errors.append(f"FAIL: Field 'log_date' must be in YYYY-MM-DD format.")

    # Check enums
    enum_checks = {
        "hours_of_service_status": ["compliant", "violation"],
        "vehicle_weight_status": ["within_limit", "overweight"],
        "hazardous_materials_status": ["compliant", "violation"],
        "billing_accuracy_status": ["correct", "discrepancy"],
        "overall_compliance": ["approved", "flagged"],
    }
    for field, valid_vals in enum_checks.items():
        val = parsed.get(field)
        if val not in valid_vals:
            errors.append(f"FAIL: Field '{field}' has invalid enum value '{val}'.")
        elif val != expected.get(field):
            errors.append(f"FAIL: Field '{field}' expected '{expected.get(field)}', got '{val}'.")

    # Check integer cargo weight
    if "total_cargo_weight_lbs" in expected:
        val = parsed.get("total_cargo_weight_lbs")
        if not isinstance(val, int) or isinstance(val, bool):
            errors.append("FAIL: 'total_cargo_weight_lbs' must be an integer.")
        elif val != expected["total_cargo_weight_lbs"]:
            errors.append(f"FAIL: 'total_cargo_weight_lbs' expected {expected['total_cargo_weight_lbs']}, got {val}.")

    # Check floats with tolerance 0.05
    for num_key in ["total_miles_driven", "total_on_duty_hours", "total_driving_hours", "total_billed_amount"]:
        if num_key in expected:
            val = parsed.get(num_key)
            if not isinstance(val, (int, float)) or isinstance(val, bool):
                errors.append(f"FAIL: '{num_key}' must be a number.")
            elif abs(float(val) - float(expected[num_key])) > 0.05:
                errors.append(f"FAIL: '{num_key}' expected {expected[num_key]}, got {val}.")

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
