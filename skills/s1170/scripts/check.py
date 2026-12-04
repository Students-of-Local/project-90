#!/usr/bin/env python3
"""Two-layer checker for s1170.

check_runtime sees only the input and the output. check_grade compares
against case["expected"] and also accepts the case's own reference_output.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SHIFTS = {"morning", "afternoon", "evening", "full_day"}
PRIORITIES = {"high", "normal", "low"}
DATE_PARTS = 3


def _parse(output: str) -> Any:
    text = output.strip()
    if text.startswith("```"):
        return None
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not str(output).strip():
        fixes.append("FIX: Output is empty.")
        return fixes
    data = _parse(output)
    if not isinstance(data, dict):
        fixes.append("FIX: Output must be one JSON object with no fences or prose.")
        return fixes
    if not isinstance(data.get("assignments"), list):
        fixes.append("FIX: 'assignments' must be an array.")
    if not isinstance(data.get("schedule_hours_total"), int) or isinstance(data.get("schedule_hours_total"), bool):
        fixes.append("FIX: 'schedule_hours_total' must be an integer.")
    for item in data.get("assignments") or []:
        if not isinstance(item, dict):
            fixes.append("FIX: Each assignment must be an object.")
            continue
        if item.get("shift") not in SHIFTS:
            fixes.append("FIX: shift must be morning, afternoon, evening or full_day.")
        if item.get("priority") not in PRIORITIES:
            fixes.append("FIX: priority must be high, normal or low.")
        d = item.get("deadline")
        if not isinstance(d, str) or len(d.split("-")) != DATE_PARTS:
            fixes.append("FIX: deadline must be YYYY-MM-DD.")
    return fixes


def _same(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return set(a) == set(b) and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    if isinstance(a, float):
        return abs(a - b) < 1e-9
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    data = _parse(output)
    expected = case.get("expected")
    if expected is None:
        expected = case.get("reference_output")
    if expected is None:
        return ["FAIL: case has no expected or reference_output."]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            return ["FAIL: expected output is not JSON."]
    if not _same(data, expected):
        errors.append("FAIL: output does not match expected answer.")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case.get("input"), output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
