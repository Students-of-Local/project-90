#!/usr/bin/env python3
"""Two-layer checker for s0668."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

GRADES = {"A", "B", "C", "D", "F"}


def _parse(output: str):
    try:
        return json.loads(output.strip())
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object with no fences or prose."]
    if set(obj.keys()) != {"course_code", "records"}:
        fixes.append("FIX: Top-level keys must be exactly course_code and records.")
    if not isinstance(obj.get("records"), list):
        fixes.append("FIX: records must be an array.")
        return fixes
    for i, r in enumerate(obj["records"]):
        if not isinstance(r, dict) or set(r.keys()) != {"student_id", "attendance_rate", "final_grade"}:
            fixes.append(f"FIX: record {i} must have exactly student_id, attendance_rate, final_grade.")
            continue
        if type(r["attendance_rate"]) not in (int, float):
            fixes.append(f"FIX: record {i} attendance_rate must be a number.")
        if r["final_grade"] not in GRADES:
            fixes.append(f"FIX: record {i} final_grade must be one of A,B,C,D,F.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = _parse(output)
    if type(obj["course_code"]) is not str or obj["course_code"] != exp["course_code"]:
        errors.append("FAIL: course_code mismatch.")
    if len(obj["records"]) != len(exp["records"]):
        errors.append("FAIL: record count mismatch.")
        return errors
    for got, want in zip(obj["records"], exp["records"]):
        if type(got["student_id"]) is not str or got["student_id"] != want["student_id"]:
            errors.append("FAIL: student_id mismatch.")
        if type(got["attendance_rate"]) not in (int, float) or not math.isclose(
            float(got["attendance_rate"]), float(want["attendance_rate"]), abs_tol=0.05
        ):
            errors.append("FAIL: attendance_rate mismatch.")
        if type(got["final_grade"]) is not str or got["final_grade"] != want["final_grade"]:
            errors.append("FAIL: final_grade mismatch.")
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
