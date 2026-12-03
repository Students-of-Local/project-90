#!/usr/bin/env python3
"""Two-layer checker for s0644: attendance rate, weighted course grade, letter, record status."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["student", "attendance_rate_percent", "course_score_percent", "letter_grade", "record_status"]
LETTERS = {"A", "B", "C", "D", "F"}
STATUS = {"complete", "incomplete"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    fixes = []
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Keys must be exactly student, attendance_rate_percent, course_score_percent, letter_grade, record_status in that order.")
    return obj, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if not isinstance(obj.get("student"), str):
        fixes.append("FIX: student must be a string.")
    for k in ("attendance_rate_percent", "course_score_percent"):
        v = obj.get(k)
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            fixes.append(f"FIX: {k} must be a number.")
    if obj.get("letter_grade") not in LETTERS:
        fixes.append("FIX: letter_grade must be one of A, B, C, D, F.")
    if obj.get("record_status") not in STATUS:
        fixes.append("FIX: record_status must be complete or incomplete.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if obj["student"] != exp["student"]:
        errors.append("FAIL: student differs.")
    for k in ("attendance_rate_percent", "course_score_percent"):
        if abs(float(obj[k]) - float(exp[k])) > 0.05:
            errors.append(f"FAIL: {k} differs.")
    if obj["letter_grade"] != exp["letter_grade"]:
        errors.append("FAIL: letter_grade differs.")
    if obj["record_status"] != exp["record_status"]:
        errors.append("FAIL: record_status differs.")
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
