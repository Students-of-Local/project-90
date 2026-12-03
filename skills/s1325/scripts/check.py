#!/usr/bin/env python3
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
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be a single JSON object."]
    for key in ("records", "pass_count", "fail_count"):
        if key not in data:
            fixes.append(f"FIX: Missing key `{key}`.")
    if not isinstance(data.get("records"), list):
        fixes.append("FIX: `records` must be an array.")
    for key in ("pass_count", "fail_count"):
        if type(data.get(key)) is not int:
            fixes.append(f"FIX: `{key}` must be an integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = _parse(output)
    exp = case["expected"]
    if data != exp:
        errors.append("FAIL: output does not match expected answer.")
    if type(data.get("pass_count")) is not int or data.get("pass_count") != exp["pass_count"]:
        errors.append("FAIL: pass_count differs.")
    if type(data.get("fail_count")) is not int or data.get("fail_count") != exp["fail_count"]:
        errors.append("FAIL: fail_count differs.")
    if data.get("records") != exp["records"]:
        errors.append("FAIL: records differ.")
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
