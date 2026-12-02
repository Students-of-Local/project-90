#!/usr/bin/env python3
"""Two-layer checker for s0626."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    for key in ("course_title", "count", "entries"):
        if key not in obj:
            fixes.append(f"FIX: Missing key {key}.")
    if isinstance(obj.get("entries"), list) and obj.get("count") != len(obj["entries"]):
        fixes.append("FIX: count must equal the number of entries.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = _parse(output)
    if type(obj.get("count")) is not int or obj["count"] != exp["count"]:
        errors.append("FAIL: count mismatch.")
    if obj.get("course_title") != exp["course_title"]:
        errors.append("FAIL: course_title mismatch.")
    if obj.get("entries") != exp["entries"]:
        errors.append("FAIL: entries mismatch.")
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
