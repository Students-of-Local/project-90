#!/usr/bin/env python3
"""Two-layer checker for s0644.

Layer 1 (check_runtime): sees only the input and the candidate output.
Layer 2 (check_grade): adds comparison to case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

ALLOWED_RECORDS = {"attendance_log", "grade_sheet", "enrollment_form", "advising_note"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception:
        return None, ["FIX: Output must be a single JSON object with no surrounding text."]


def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    for key in ("course_code", "term", "students", "missing_records"):
        if key not in obj:
            fixes.append(f"FIX: Required key '{key}' is missing.")
    if fixes:
        return fixes
    if not isinstance(obj["students"], list):
        fixes.append("FIX: 'students' must be an array.")
    if not isinstance(obj["missing_records"], list):
        fixes.append("FIX: 'missing_records' must be an array.")
    for s in obj.get("students", []) if isinstance(obj.get("students"), list) else []:
        if not isinstance(s, dict):
            fixes.append("FIX: Each student entry must be an object.")
            continue
        for k in ("name", "attendance_rate_percent", "grade_percent", "missing_records"):
            if k not in s:
                fixes.append("FIX: Each student needs the keys name, attendance_rate_percent, grade_percent, missing_records.")
                break
        for k in ("attendance_rate_percent", "grade_percent"):
            if k in s and not _is_num(s[k]):
                fixes.append("FIX: Percent fields must be JSON numbers, not strings.")
        if isinstance(s.get("missing_records"), list):
            for r in s["missing_records"]:
                if r not in ALLOWED_RECORDS:
                    fixes.append("FIX: Record names must be drawn from the allowed record enum.")
    return fixes


def _same_number(a: Any, b: Any) -> bool:
    if not (_is_num(a) and _is_num(b)):
        return False
    return abs(a - b) < 0.005


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj.get("course_code") != exp["course_code"]:
        errors.append("FAIL: course_code differs.")
    if obj.get("term") != exp["term"]:
        errors.append("FAIL: term differs.")
    if sorted(obj.get("missing_records", [])) != sorted(exp["missing_records"]) or obj.get("missing_records") != exp["missing_records"]:
        errors.append("FAIL: top-level missing_records differs.")
    if len(obj["students"]) != len(exp["students"]):
        errors.append("FAIL: student count differs.")
        return errors
    for got, want in zip(obj["students"], exp["students"]):
        if got.get("name") != want["name"]:
            errors.append("FAIL: student name differs.")
        if not _same_number(got.get("attendance_rate_percent"), want["attendance_rate_percent"]):
            errors.append("FAIL: attendance_rate_percent differs.")
        if not _same_number(got.get("grade_percent"), want["grade_percent"]):
            errors.append("FAIL: grade_percent differs.")
        if got.get("missing_records") != want["missing_records"]:
            errors.append("FAIL: student missing_records differs.")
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
