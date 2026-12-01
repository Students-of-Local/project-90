#!/usr/bin/env python3
"""Two-layer checker for s0218."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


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
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    for key in ("project", "milestones", "on_time_count", "late_count"):
        if key not in data:
            fixes.append(f"FIX: Missing key '{key}'.")
    if isinstance(data.get("on_time_count"), bool) or not isinstance(data.get("on_time_count"), int):
        fixes.append("FIX: on_time_count must be an integer.")
    if isinstance(data.get("late_count"), bool) or not isinstance(data.get("late_count"), int):
        fixes.append("FIX: late_count must be an integer.")
    ms = data.get("milestones")
    if not isinstance(ms, list):
        fixes.append("FIX: milestones must be a list.")
    else:
        for m in ms:
            if not isinstance(m, dict) or m.get("status") not in ("on_time", "late"):
                fixes.append("FIX: each milestone needs status 'on_time' or 'late'.")
                break
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    exp = case["expected"]
    if type(data) is not dict or set(data) != set(exp):
        return ["FAIL: keys differ from expected."]
    if data["project"] != exp["project"]:
        errors.append("FAIL: project differs.")
    if data["milestones"] != exp["milestones"]:
        errors.append("FAIL: milestones differ.")
    if type(data["on_time_count"]) is not int or data["on_time_count"] != exp["on_time_count"]:
        errors.append("FAIL: on_time_count differs.")
    if type(data["late_count"]) is not int or data["late_count"] != exp["late_count"]:
        errors.append("FAIL: late_count differs.")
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
