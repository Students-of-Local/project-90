#!/usr/bin/env python3
"""Two-layer checker for s0813: interpret clinical test results."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = ["test_name", "measured_value", "unit", "category", "interpretation"]
CATEGORIES = {"within", "below", "above"}
INTERPRETATIONS = {"normal", "abnormal-low", "abnormal-high"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != set(REQUIRED_KEYS):
        fixes.append("FIX: Output must have exactly the keys test_name, measured_value, unit, category, interpretation.")
    if obj.get("category") not in CATEGORIES:
        fixes.append("FIX: category must be one of within, below, above.")
    if obj.get("interpretation") not in INTERPRETATIONS:
        fixes.append("FIX: interpretation must be one of normal, abnormal-low, abnormal-high.")
    mv = obj.get("measured_value")
    if not (isinstance(mv, (int, float)) and not isinstance(mv, bool)):
        fixes.append("FIX: measured_value must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for key in REQUIRED_KEYS:
        ev = exp[key]
        ov = obj[key]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if type(ev) is not type(ov) or ev != ov:
                errors.append(f"FAIL: {key} mismatch (expected {ev!r}, got {ov!r}).")
        elif isinstance(ev, (int, float)):
            if not isinstance(ov, (int, float)) or abs(float(ov) - float(ev)) > 1e-9:
                errors.append(f"FAIL: {key} mismatch (expected {ev!r}, got {ov!r}).")
        else:
            if type(ov) is not type(ev) or ov != ev:
                errors.append(f"FAIL: {key} mismatch (expected {ev!r}, got {ov!r}).")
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
