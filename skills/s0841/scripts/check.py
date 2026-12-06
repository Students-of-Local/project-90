from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = [
    "patient_id",
    "encounter_id",
    "primary_diagnosis_code",
    "secondary_diagnosis_codes",
    "procedure_codes",
    "total_billed_amount",
    "approved_cost_amount",
    "cost_variance_amount",
    "cost_control_status",
    "research_registry_eligible",
    "care_quality_measure_met",
]


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]

    try:
        data = json.loads(output)
    except Exception as e:
        return [f"FIX: Output must be valid JSON: {e}"]

    if not isinstance(data, dict):
        return ["FIX: Root JSON value must be an object."]

    for k in REQUIRED_KEYS:
        if k not in data:
            fixes.append(f"FIX: Missing required property '{k}'.")

    for k in data:
        if k not in REQUIRED_KEYS:
            fixes.append(f"FIX: Unexpected extra property '{k}'.")

    if fixes:
        return fixes

    for sk in ["patient_id", "encounter_id", "primary_diagnosis_code"]:
        if not isinstance(data[sk], str):
            fixes.append(f"FIX: Field '{sk}' must be a string.")

    for ak in ["secondary_diagnosis_codes", "procedure_codes"]:
        if not isinstance(data[ak], list):
            fixes.append(f"FIX: Field '{ak}' must be an array.")
        else:
            for i, elem in enumerate(data[ak]):
                if not isinstance(elem, str):
                    fixes.append(f"FIX: Field '{ak}[{i}]' must be a string.")

    for nk in ["total_billed_amount", "approved_cost_amount", "cost_variance_amount"]:
        val = data[nk]
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
            fixes.append(f"FIX: Field '{nk}' must be a finite number.")

    if data["cost_control_status"] not in ["under_threshold", "exceeds_threshold"]:
        fixes.append("FIX: 'cost_control_status' must be 'under_threshold' or 'exceeds_threshold'.")

    if data["research_registry_eligible"] not in ["yes", "no"]:
        fixes.append("FIX: 'research_registry_eligible' must be 'yes' or 'no'.")

    if data["care_quality_measure_met"] not in ["yes", "no"]:
        fixes.append("FIX: 'care_quality_measure_met' must be 'yes' or 'no'.")

    return fixes


def _compare_values(expected: Any, actual: Any, path: str) -> list[str]:
    errors: list[str] = []
    if isinstance(expected, bool):
        if not isinstance(actual, bool) or expected != actual:
            errors.append(f"FAIL: {path} expected bool {expected}, got {actual} ({type(actual).__name__})")
        return errors

    if isinstance(expected, int) and not isinstance(expected, bool):
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            errors.append(f"FAIL: {path} expected integer {expected}, got {actual} ({type(actual).__name__})")
        elif isinstance(actual, float) and not actual.is_integer():
            errors.append(f"FAIL: {path} expected whole integer {expected}, got float {actual}")
        elif int(actual) != expected:
            errors.append(f"FAIL: {path} expected integer {expected}, got {actual}")
        return errors

    if isinstance(expected, float):
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            errors.append(f"FAIL: {path} expected number {expected}, got {actual} ({type(actual).__name__})")
        elif abs(float(actual) - expected) > 1e-4:
            errors.append(f"FAIL: {path} expected number {expected}, got {actual}")
        return errors

    if isinstance(expected, str):
        if not isinstance(actual, str):
            errors.append(f"FAIL: {path} expected string {expected!r}, got {actual!r} ({type(actual).__name__})")
        elif actual != expected:
            errors.append(f"FAIL: {path} expected {expected!r}, got {actual!r}")
        return errors

    if isinstance(expected, list):
        if not isinstance(actual, list):
            errors.append(f"FAIL: {path} expected list, got {type(actual).__name__}")
            return errors
        if len(expected) != len(actual):
            errors.append(f"FAIL: {path} expected length {len(expected)}, got {len(actual)}")
            return errors
        for i, (exp_i, act_i) in enumerate(zip(expected, actual)):
            errors.extend(_compare_values(exp_i, act_i, f"{path}[{i}]"))
        return errors

    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            errors.append(f"FAIL: {path} expected dict, got {type(actual).__name__}")
            return errors
        for k in expected:
            if k not in actual:
                errors.append(f"FAIL: {path}.{k} is missing")
            else:
                errors.extend(_compare_values(expected[k], actual[k], f"{path}.{k}"))
        for k in actual:
            if k not in expected:
                errors.append(f"FAIL: {path}.{k} is unexpected extra key")
        return errors

    if actual != expected:
        errors.append(f"FAIL: {path} expected {expected!r}, got {actual!r}")
    return errors


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    expected = case.get("expected")
    if expected is None:
        return ["FAIL: Case is missing 'expected' value"]

    actual = json.loads(output)
    errors.extend(_compare_values(expected, actual, "root"))
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = check_runtime(case.get("input"), output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
