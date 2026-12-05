#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

TOP_KEYS = {
    "log_date", "total_driving_hours", "total_on_duty_hours", "total_off_duty_hours",
    "cycle_hours_after", "hours_compliant", "violation_codes", "service_statuses", "service_compliant"
}
SERVICE_KEYS = {"service_type", "status", "miles_until_due", "days_until_due"}
VIOLATION_ENUM = {"none", "driving_over_limit", "on_duty_over_limit", "off_duty_under_min", "cycle_over_limit"}
STATUS_ENUM = {"ok", "due_soon", "overdue"}


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _date_ok(v: Any) -> bool:
    if not isinstance(v, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
        return False
    try:
        datetime.strptime(v, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    try:
        data = json.loads(output)
    except Exception:
        return ["FIX: Output is not valid JSON."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    if set(data.keys()) != TOP_KEYS:
        fixes.append("FIX: Output keys must be exactly the required schema keys.")
        return fixes
    if not _date_ok(data.get("log_date")):
        fixes.append("FIX: log_date must be a valid YYYY-MM-DD date.")
    for key in ("total_driving_hours", "total_on_duty_hours", "total_off_duty_hours", "cycle_hours_after"):
        if not _is_num(data.get(key)):
            fixes.append(f"FIX: {key} must be a finite number.")
    if data.get("hours_compliant") not in {"compliant", "violation"}:
        fixes.append("FIX: hours_compliant must be compliant or violation.")
    vc = data.get("violation_codes")
    if not isinstance(vc, list) or any(not isinstance(x, str) or x not in VIOLATION_ENUM for x in vc):
        fixes.append("FIX: violation_codes must be a list of allowed enum values.")
    if data.get("service_compliant") not in {"compliant", "noncompliant"}:
        fixes.append("FIX: service_compliant must be compliant or noncompliant.")
    services = data.get("service_statuses")
    if not isinstance(services, list):
        fixes.append("FIX: service_statuses must be a list.")
        return fixes
    if not isinstance(case_input, dict) or not isinstance(case_input.get("service_records"), list):
        fixes.append("FIX: Input service_records are missing or invalid.")
        return fixes
    records = case_input["service_records"]
    if len(services) != len(records):
        fixes.append("FIX: service_statuses must have one item per input service record, in order.")
        return fixes
    for i, item in enumerate(services):
        if not isinstance(item, dict) or set(item.keys()) != SERVICE_KEYS:
            fixes.append(f"FIX: service_statuses[{i}] keys are invalid.")
            continue
        expected_type = records[i].get("service_type") if isinstance(records[i], dict) else None
        if item.get("service_type") != expected_type:
            fixes.append(f"FIX: service_statuses[{i}].service_type must copy the input value.")
        if item.get("status") not in STATUS_ENUM:
            fixes.append(f"FIX: service_statuses[{i}].status must be ok, due_soon, or overdue.")
        for key in ("miles_until_due", "days_until_due"):
            if not _is_int(item.get(key)) or item.get(key) < 0:
                fixes.append(f"FIX: service_statuses[{i}].{key} must be a non-negative integer.")
    return fixes


def _compare(expected: Any, actual: Any, path: str, errors: list[str]) -> None:
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            errors.append(f"FAIL: {path} must be an object.")
            return
        if set(expected.keys()) != set(actual.keys()):
            errors.append(f"FAIL: {path} keys differ.")
            return
        for key in expected:
            _compare(expected[key], actual[key], f"{path}.{key}", errors)
        return
    if isinstance(expected, list):
        if not isinstance(actual, list):
            errors.append(f"FAIL: {path} must be an array.")
            return
        if len(expected) != len(actual):
            errors.append(f"FAIL: {path} length differs.")
            return
        for i, (e, a) in enumerate(zip(expected, actual)):
            _compare(e, a, f"{path}[{i}]", errors)
        return
    if isinstance(expected, str):
        if not isinstance(actual, str) or actual != expected:
            errors.append(f"FAIL: {path} string differs.")
        return
    if isinstance(expected, bool):
        if not isinstance(actual, bool) or actual != expected:
            errors.append(f"FAIL: {path} boolean differs.")
        return
    if isinstance(expected, int):
        if not _is_int(actual) and not (isinstance(actual, float) and actual.is_integer()):
            errors.append(f"FAIL: {path} must be an integer.")
        elif actual != expected:
            errors.append(f"FAIL: {path} integer differs.")
        return
    if isinstance(expected, float):
        if not _is_num(actual):
            errors.append(f"FAIL: {path} must be a number.")
        elif abs(actual - expected) > 1e-6:
            errors.append(f"FAIL: {path} number differs.")
        return
    if expected is None:
        if actual is not None:
            errors.append(f"FAIL: {path} must be null.")
        return
    errors.append(f"FAIL: {path} has unsupported expected type.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    try:
        actual = json.loads(output)
        expected = case["expected"]
    except Exception:
        return ["FAIL: Could not parse output or expected answer."]
    _compare(expected, actual, "$", errors)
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
