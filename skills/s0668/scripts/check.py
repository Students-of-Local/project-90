#!/usr/bin/env python3
"""Two-layer checker for s0668."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output.strip())
    except (ValueError, TypeError):
        return None


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _close(a: Any, b: Any) -> bool:
    if not (_is_num(a) and _is_num(b)):
        return False
    if isinstance(a, int) and isinstance(b, int):
        return a == b
    return abs(float(a) - float(b)) < 0.005


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    if "```" in output:
        fixes.append("FIX: Remove markdown fences.")
    obj = _parse(output)
    if not isinstance(obj, dict):
        fixes.append("FIX: Output must be one JSON object.")
        return fixes
    if set(obj.keys()) != {"student", "course", "attendance", "final_grade"}:
        fixes.append("FIX: Top-level keys must be student, course, attendance, final_grade.")
    att = obj.get("attendance")
    if not isinstance(att, dict) or set(att.keys()) != {"sessions_held", "sessions_attended", "attendance_rate_percent"}:
        fixes.append("FIX: attendance must have sessions_held, sessions_attended, attendance_rate_percent.")
    if not _is_num(obj.get("final_grade")):
        fixes.append("FIX: final_grade must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj = _parse(output)
    exp = case["expected"]
    if not isinstance(obj, dict):
        return errors or ["FAIL: not an object"]
    if not isinstance(obj.get("student"), str) or obj["student"] != exp["student"]:
        errors.append("FAIL: student mismatch")
    if not isinstance(obj.get("course"), str) or obj["course"] != exp["course"]:
        errors.append("FAIL: course mismatch")
    att = obj.get("attendance", {})
    ea = exp["attendance"]
    if not isinstance(att, dict):
        errors.append("FAIL: attendance not object")
    else:
        for k in ("sessions_held", "sessions_attended"):
            if type(att.get(k)) is not int or att.get(k) != ea[k]:
                errors.append(f"FAIL: {k} mismatch")
        if not _close(att.get("attendance_rate_percent"), ea["attendance_rate_percent"]):
            errors.append("FAIL: attendance_rate_percent mismatch")
    if not _close(obj.get("final_grade"), exp["final_grade"]):
        errors.append("FAIL: final_grade mismatch")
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
