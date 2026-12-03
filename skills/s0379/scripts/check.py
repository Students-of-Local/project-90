#!/usr/bin/env python3
"""Deterministic two-layer checker for skill s0379."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["project_name", "design", "structure", "materials", "color", "equipment", "estimated_cost_usd", "construction_weeks"]
STRING_KEYS = ["project_name", "design", "structure", "materials", "color", "equipment"]
INT_KEYS = ["estimated_cost_usd", "construction_weeks"]


def _parse(output: str):
    try:
        return json.loads(output), []
    except Exception as exc:
        return None, [f"FIX: Output is not valid JSON ({exc}). Return one JSON object only."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    missing = [k for k in KEYS if k not in obj]
    if missing:
        fixes.append(f"FIX: Missing keys: {', '.join(missing)}.")
    extra = [k for k in obj if k not in KEYS]
    if extra:
        fixes.append(f"FIX: Remove extra keys: {', '.join(extra)}.")
    for k in STRING_KEYS:
        if k in obj and not isinstance(obj[k], str):
            fixes.append(f"FIX: {k} must be a string.")
    for k in INT_KEYS:
        if k in obj and (not isinstance(obj[k], int) or isinstance(obj[k], bool)):
            fixes.append(f"FIX: {k} must be an integer with no decimals or quotes.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in STRING_KEYS:
        if type(obj[k]) is not str or obj[k] != exp[k]:
            errors.append(f"FAIL: {k} expected {exp[k]!r}, got {obj[k]!r}.")
    for k in INT_KEYS:
        if type(obj[k]) is not int or obj[k] != exp[k]:
            errors.append(f"FAIL: {k} expected {exp[k]!r}, got {obj[k]!r}.")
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
