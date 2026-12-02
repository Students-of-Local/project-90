#!/usr/bin/env python3
"""Deterministic two-layer checker for the rate-metrics skill."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

ALLOWED_TYPES = {
    "on_time_delivery_rate",
    "order_fulfillment_rate",
    "inventory_turns",
    "defect_percentage",
    "average_defects_per_unit",
}
ALLOWED_UNITS = {"percent", "turns", "defects_per_unit"}


def check_runtime(case_input: Any, output: str) -> list[str]:
    """Return a list of FIX: strings. Empty list means runtime check passed."""
    fixes: list[str] = []
    trimmed = output.strip()
    if not trimmed:
        fixes.append("FIX: Output is empty.")
        return fixes

    try:
        data = json.loads(trimmed)
    except Exception as e:
        fixes.append(f"FIX: Output is not valid JSON: {e}")
        return fixes

    if not isinstance(data, dict):
        fixes.append("FIX: Output must be a JSON object.")
        return fixes

    allowed_keys = {"metric_id", "metric_type", "metric_value", "unit"}
    extra_keys = set(data.keys()) - allowed_keys
    if extra_keys:
        fixes.append(f"FIX: Output contains unexpected keys: {sorted(extra_keys)}")

    missing_keys = allowed_keys - set(data.keys())
    if missing_keys:
        fixes.append(f"FIX: Output missing required keys: {sorted(missing_keys)}")

    if "metric_id" in data and not isinstance(data["metric_id"], str):
        fixes.append("FIX: 'metric_id' must be a string.")

    if "metric_type" in data:
        if not isinstance(data["metric_type"], str):
            fixes.append("FIX: 'metric_type' must be a string.")
        elif data["metric_type"] not in ALLOWED_TYPES:
            fixes.append(f"FIX: 'metric_type' must be one of {sorted(ALLOWED_TYPES)}.")

    if "metric_value" in data:
        val = data["metric_value"]
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            fixes.append("FIX: 'metric_value' must be a numeric value.")
        elif math.isnan(val) or math.isinf(val):
            fixes.append("FIX: 'metric_value' must be finite.")

    if "unit" in data:
        if not isinstance(data["unit"], str):
            fixes.append("FIX: 'unit' must be a string.")
        elif data["unit"] not in ALLOWED_UNITS:
            fixes.append(f"FIX: 'unit' must be one of {sorted(ALLOWED_UNITS)}.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    """Return a list of FAIL: strings (includes runtime checks + hidden expected checks)."""
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    expected = case.get("expected")
    if not isinstance(expected, dict):
        errors.append("FAIL: case missing expected object.")
        return errors

    data = json.loads(output.strip())

    # Strict type and equality checks on all expected fields
    for key in ["metric_id", "metric_type", "unit"]:
        if type(data.get(key)) is not type(expected.get(key)):
            errors.append(f"FAIL: Field '{key}' type mismatch. Expected {type(expected.get(key))}, got {type(data.get(key))}.")
        elif data.get(key) != expected.get(key):
            errors.append(f"FAIL: Field '{key}' mismatch. Expected {expected.get(key)!r}, got {data.get(key)!r}.")

    exp_val = expected.get("metric_value")
    got_val = data.get("metric_value")
    if isinstance(got_val, bool) or not isinstance(got_val, (int, float)):
        errors.append("FAIL: 'metric_value' must be numeric.")
    else:
        # Tolerance smaller than one unit of the answer's last written digit (2 decimals -> 0.005)
        if abs(got_val - exp_val) > 0.005:
            errors.append(f"FAIL: 'metric_value' mismatch. Expected {exp_val}, got {got_val}.")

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
