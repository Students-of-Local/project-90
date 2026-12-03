#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VALID_PRIORITY = {"critical", "high", "medium", "low"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:
        return None, f"FIX: Output is not valid JSON ({e})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in ("feature_name", "priority", "test_specifications"):
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    if obj.get("priority") not in VALID_PRIORITY:
        fixes.append("FIX: priority must be critical, high, medium or low.")
    specs = obj.get("test_specifications")
    if not isinstance(specs, list):
        fixes.append("FIX: test_specifications must be an array.")
    else:
        for i, s in enumerate(specs, start=1):
            if not isinstance(s, dict):
                fixes.append(f"FIX: test_specifications item {i} must be an object.")
                continue
            for k in ("test_id", "name", "precondition", "action", "expected_result"):
                if not isinstance(s.get(k), str):
                    fixes.append(f"FIX: test_specifications item {i} field {k} must be a string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj["feature_name"]) is not str or obj["feature_name"] != exp["feature_name"]:
        errors.append("FAIL: feature_name mismatch.")
    if type(obj["priority"]) is not str or obj["priority"] != exp["priority"]:
        errors.append("FAIL: priority mismatch.")
    if type(obj["test_specifications"]) is not list or obj["test_specifications"] != exp["test_specifications"]:
        errors.append("FAIL: test_specifications mismatch.")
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
