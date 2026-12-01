#!/usr/bin/env python3
"""Checker for s0052: budget summary JSON."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["budget_id", "currency", "total_planned", "total_disbursed", "remaining", "percent_used"]
NUMERIC = {"total_planned", "total_disbursed", "remaining", "percent_used"}
STRING = {"budget_id", "currency"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown code fences; output raw JSON only."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Top-level value must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove extra keys: " + ", ".join(extra) + ".")
    for k in STRING:
        if k in obj and not isinstance(obj[k], str):
            fixes.append(f"FIX: {k} must be a JSON string.")
    for k in NUMERIC:
        if k in obj and (isinstance(obj[k], bool) or not isinstance(obj[k], (int, float))):
            fixes.append(f"FIX: {k} must be a JSON number, not a string or boolean.")
    return fixes


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= 0.005


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        if k in STRING:
            if obj[k] != exp[k]:
                errors.append(f"FAIL: {k} expected {exp[k]!r}, got {obj[k]!r}.")
        else:
            if type(obj[k]) is not type(exp[k]) and not (isinstance(obj[k], (int, float)) and isinstance(exp[k], (int, float))):
                errors.append(f"FAIL: {k} wrong JSON type.")
            elif not _close(float(obj[k]), float(exp[k])):
                errors.append(f"FAIL: {k} expected {exp[k]}, got {obj[k]}.")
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
