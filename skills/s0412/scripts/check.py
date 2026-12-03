#!/usr/bin/env python3
"""Deterministic two-layer checker for s0412."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = ("current", "due_soon", "overdue")


def _parse(output: str) -> dict[str, Any] | None:
    try:
        obj = json.loads(output.strip())
    except (ValueError, TypeError):
        return None
    return obj if isinstance(obj, dict) else None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output must be one JSON object with no fences or prose."]
    required = {"unit_name", "interval_days", "next_due_day", "status"}
    if set(obj.keys()) != required:
        fixes.append("FIX: Output must contain exactly the keys unit_name, interval_days, next_due_day, status.")
    if not isinstance(obj.get("unit_name"), str):
        fixes.append("FIX: unit_name must be a string.")
    for key in ("interval_days", "next_due_day"):
        v = obj.get(key)
        if not isinstance(v, int) or isinstance(v, bool):
            fixes.append(f"FIX: {key} must be an integer, not a string or float.")
    if obj.get("status") not in STATUSES:
        fixes.append("FIX: status must be one of current, due_soon, overdue.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for key in ("unit_name", "status"):
        if obj[key] != exp[key]:
            errors.append(f"FAIL: {key} expected {exp[key]!r}, got {obj[key]!r}.")
    for key in ("interval_days", "next_due_day"):
        if type(obj[key]) is not type(exp[key]) or obj[key] != exp[key]:
            errors.append(f"FAIL: {key} expected {exp[key]!r}, got {obj[key]!r}.")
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
