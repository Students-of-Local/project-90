#!/usr/bin/env python3
"""Two-layer checker for s0822."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ["subject_id", "subject_type", "date", "start_time", "duration_minutes", "scanner"]


def _parse(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    try:
        obj = json.loads(output.strip())
    except (json.JSONDecodeError, ValueError):
        return None, ["FIX: Output must be a single JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Use exactly the keys subject_id, subject_type, date, start_time, duration_minutes, scanner.")
        return fixes
    if obj["subject_type"] not in ("research", "clinical"):
        fixes.append("FIX: subject_type must be research or clinical.")
    if obj["scanner"] not in ("scanner_a", "scanner_b"):
        fixes.append("FIX: scanner must be scanner_a or scanner_b.")
    if not isinstance(obj["duration_minutes"], int) or isinstance(obj["duration_minutes"], bool):
        fixes.append("FIX: duration_minutes must be an integer.")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(obj["date"])):
        fixes.append("FIX: date must be YYYY-MM-DD.")
    if not re.fullmatch(r"\d{2}:\d{2}", str(obj["start_time"])):
        fixes.append("FIX: start_time must be HH:MM.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: {k} has wrong type.")
        elif obj[k] != exp[k]:
            errors.append(f"FAIL: {k} differs from expected.")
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
