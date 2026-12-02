from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any


REQUIRED_FIELDS = [
    "project_name",
    "planned_value",
    "earned_value",
    "actual_cost",
    "budget_at_completion",
    "cost_variance",
    "schedule_variance",
    "cost_performance_index",
    "schedule_performance_index",
    "estimate_at_completion",
    "cost_status",
    "schedule_status",
]

ALLOWED_COST_STATUS = {"under_budget", "on_budget", "over_budget"}
ALLOWED_SCHED_STATUS = {"ahead_of_schedule", "on_schedule", "behind_schedule"}


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    trimmed = output.strip()
    if not trimmed:
        return ["FIX: Output is empty."]

    try:
        parsed = json.loads(trimmed)
    except Exception as exc:
        return [f"FIX: Output is not valid JSON: {exc}"]

    if not isinstance(parsed, dict):
        return ["FIX: Output root must be a JSON object."]

    for field in REQUIRED_FIELDS:
        if field not in parsed:
            fixes.append(f"FIX: Missing required field '{field}'.")

    extra = set(parsed.keys()) - set(REQUIRED_FIELDS)
    if extra:
        fixes.append(f"FIX: Extraneous fields found: {sorted(extra)}.")

    if "project_name" in parsed and not isinstance(parsed["project_name"], str):
        fixes.append("FIX: 'project_name' must be a string.")

    numeric_fields = [
        "planned_value",
        "earned_value",
        "actual_cost",
        "budget_at_completion",
        "cost_variance",
        "schedule_variance",
        "cost_performance_index",
        "schedule_performance_index",
        "estimate_at_completion",
    ]
    for num_f in numeric_fields:
        if num_f in parsed:
            val = parsed[num_f]
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                fixes.append(f"FIX: Field '{num_f}' must be a number.")
            elif math.isnan(val) or math.isinf(val):
                fixes.append(f"FIX: Field '{num_f}' must be finite.")

    if "cost_status" in parsed:
        if parsed["cost_status"] not in ALLOWED_COST_STATUS:
            fixes.append(f"FIX: 'cost_status' must be one of {sorted(ALLOWED_COST_STATUS)}.")

    if "schedule_status" in parsed:
        if parsed["schedule_status"] not in ALLOWED_SCHED_STATUS:
            fixes.append(f"FIX: 'schedule_status' must be one of {sorted(ALLOWED_SCHED_STATUS)}.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    expected = case.get("expected")
    if expected is None:
        return ["FAIL: Missing expected ground truth in case."]

    parsed = json.loads(output.strip())

    if parsed.keys() != expected.keys():
        return [f"FAIL: Keys do not match expected. Expected {sorted(expected.keys())}, got {sorted(parsed.keys())}."]

    for key, exp_val in expected.items():
        act_val = parsed[key]
        if type(exp_val) is not type(act_val) and not (isinstance(exp_val, (int, float)) and isinstance(act_val, (int, float)) and not isinstance(act_val, bool)):
            errors.append(f"FAIL: Field '{key}' type mismatch. Expected {type(exp_val).__name__}, got {type(act_val).__name__}.")
            continue

        if isinstance(exp_val, (int, float)):
            tol = 0.005
            if abs(float(act_val) - float(exp_val)) > tol:
                errors.append(f"FAIL: Field '{key}' value mismatch. Expected {exp_val}, got {act_val}.")
        else:
            if act_val != exp_val:
                errors.append(f"FAIL: Field '{key}' value mismatch. Expected {exp_val!r}, got {act_val!r}.")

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
