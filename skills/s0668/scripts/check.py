#!/usr/bin/env python3
"""Two-layer checker for s0668 (student records maintenance)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"complete", "missing_grades", "missing_attendance"}
TOL = 0.051


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output must be a single JSON object ({exc})."


def _num_ok(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict) or set(obj) != {"course", "students"}:
        return ["FIX: Top level must be an object with exactly course and students."]
    if not isinstance(obj["course"], str):
        fixes.append("FIX: course must be a string.")
    if not isinstance(obj["students"], list):
        return fixes + ["FIX: students must be an array."]
    for i, s in enumerate(obj["students"]):
        if not isinstance(s, dict) or set(s) != {"name", "attendance_percent", "grade_percent", "record_status"}:
            fixes.append(f"FIX: students[{i}] must have exactly name, attendance_percent, grade_percent, record_status.")
            continue
        if not isinstance(s["name"], str):
            fixes.append(f"FIX: students[{i}].name must be a string.")
        for k in ("attendance_percent", "grade_percent"):
            if not _num_ok(s[k]) or not (0 <= s[k] <= 100):
                fixes.append(f"FIX: students[{i}].{k} must be a number from 0 to 100.")
        if s["record_status"] not in STATUSES:
            fixes.append(f"FIX: students[{i}].record_status must be complete, missing_grades, or missing_attendance.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output.strip())
    if obj["course"] != exp["course"]:
        errors.append("FAIL: course mismatch.")
    if len(obj["students"]) != len(exp["students"]):
        errors.append("FAIL: student count mismatch.")
        return errors
    for i, (g, e) in enumerate(zip(obj["students"], exp["students"])):
        if g["name"] != e["name"]:
            errors.append(f"FAIL: students[{i}].name mismatch.")
        if g["record_status"] != e["record_status"]:
            errors.append(f"FAIL: students[{i}].record_status mismatch.")
        for k in ("attendance_percent", "grade_percent"):
            if not _num_ok(g[k]) or abs(float(g[k]) - float(e[k])) > TOL:
                errors.append(f"FAIL: students[{i}].{k} mismatch.")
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
