#!/usr/bin/env python3
"""Two-layer checker for s1170: office schedules, deadlines and duty assignments."""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date
from pathlib import Path
from typing import Any


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-6


def check_runtime(case_input: Any, output: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, dict):
        return ["FIX: Output must be one JSON object."]
    for key in ("schedule", "assignments"):
        if key not in output or not isinstance(output[key], list):
            fixes.append(f"FIX: Field '{key}' must be an array.")
    if fixes:
        return fixes
    for row in output["assignments"]:
        if not isinstance(row, dict):
            fixes.append("FIX: Each assignment must be an object.")
            continue
        if row.get("priority") not in ("high", "normal", "low"):
            fixes.append("FIX: priority must be high, normal or low.")
        try:
            date.fromisoformat(str(row.get("due_date")))
        except ValueError:
            fixes.append("FIX: due_date must be a real YYYY-MM-DD date.")
    return fixes


def check_grade(case: dict[str, Any], output_text: Any) -> list[str]:
    if isinstance(output_text, str):
        try:
            output = json.loads(output_text)
        except json.JSONDecodeError:
            return ["FAIL: Output is not valid JSON."]
    else:
        output = output_text
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    exp = case["expected"]
    if set(output.keys()) != set(exp.keys()):
        errors.append("FAIL: top-level keys differ from expected.")
    if len(output["schedule"]) != len(exp["schedule"]):
        errors.append("FAIL: schedule length differs.")
    else:
        for got, want in zip(output["schedule"], exp["schedule"]):
            if not isinstance(got, dict) or got.get("name") != want["name"]:
                errors.append("FAIL: schedule name differs.")
            if not isinstance(got, dict) or not (_is_num(got.get("shift_hours")) and _close(got["shift_hours"], want["shift_hours"])):
                errors.append("FAIL: shift_hours differs.")
    if len(output["assignments"]) != len(exp["assignments"]):
        errors.append("FAIL: assignments length differs.")
    else:
        for got, want in zip(output["assignments"], exp["assignments"]):
            if got.get("title") != want["title"]:
                errors.append("FAIL: title differs.")
            if got.get("due_date") != want["due_date"]:
                errors.append("FAIL: due_date differs.")
            if not (_is_num(got.get("hours_needed")) and _close(got["hours_needed"], want["hours_needed"])):
                errors.append("FAIL: hours_needed differs.")
            if got.get("priority") != want["priority"]:
                errors.append("FAIL: priority differs.")
            if type(got.get("days_until_due")) is not int or got["days_until_due"] != want["days_until_due"]:
                errors.append("FAIL: days_until_due differs.")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case.get("input"), json.loads(output)) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
