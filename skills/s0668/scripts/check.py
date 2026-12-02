#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED_LETTERS = {"A", "B", "C", "D", "F", "none"}
ALLOWED_STATUS = {"complete", "missing_grade", "missing_attendance"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict) or set(data) != {"course", "records"}:
        fixes.append("FIX: Top-level object must have exactly the keys course and records.")
        return fixes
    if not isinstance(data["records"], list):
        fixes.append("FIX: records must be an array.")
        return fixes
    for i, r in enumerate(data["records"]):
        if not isinstance(r, dict) or set(r) != {"name", "attendance_rate", "letter_grade", "record_status"}:
            fixes.append(f"FIX: record {i} must have exactly the four required keys.")
            continue
        if not isinstance(r["attendance_rate"], (int, float)) or isinstance(r["attendance_rate"], bool):
            fixes.append(f"FIX: record {i} attendance_rate must be a number.")
        if r["letter_grade"] not in ALLOWED_LETTERS:
            fixes.append(f"FIX: record {i} letter_grade must be one of A,B,C,D,F,none.")
        if r["record_status"] not in ALLOWED_STATUS:
            fixes.append(f"FIX: record {i} record_status is not an allowed value.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    got = json.loads(output)
    if got.get("course") != expected["course"]:
        errors.append("FAIL: course differs from expected.")
    if len(got["records"]) != len(expected["records"]):
        errors.append("FAIL: number of records differs from expected.")
        return errors
    for i, (g, e) in enumerate(zip(got["records"], expected["records"])):
        if g["name"] != e["name"]:
            errors.append(f"FAIL: record {i} name differs.")
        if not isinstance(g["attendance_rate"], (int, float)) or abs(g["attendance_rate"] - e["attendance_rate"]) > 0.05:
            errors.append(f"FAIL: record {i} attendance_rate differs.")
        if g["letter_grade"] != e["letter_grade"]:
            errors.append(f"FAIL: record {i} letter_grade differs.")
        if g["record_status"] != e["record_status"]:
            errors.append(f"FAIL: record {i} record_status differs.")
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
