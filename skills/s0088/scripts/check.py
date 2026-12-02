#!/usr/bin/env python3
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
        return None, f"FIX: Output is not valid JSON ({exc}). Return one JSON object only."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    for key in ("entity", "period", "overall_compliant", "items"):
        if key not in obj:
            fixes.append(f"FIX: Missing key {key}.")
    if isinstance(obj.get("overall_compliant"), bool) is False and "overall_compliant" in obj:
        fixes.append("FIX: overall_compliant must be true or false.")
    for item in obj.get("items", []) if isinstance(obj.get("items"), list) else []:
        if not isinstance(item, dict) or item.get("status") not in ("compliant", "non_compliant"):
            fixes.append("FIX: Each item status must be compliant or non_compliant.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj) is not dict or set(obj) != set(exp):
        return ["FAIL: Top-level keys differ from expected."]
    if type(obj["entity"]) is not str or obj["entity"] != exp["entity"]:
        errors.append("FAIL: entity differs.")
    if type(obj["period"]) is not str or obj["period"] != exp["period"]:
        errors.append("FAIL: period differs.")
    if type(obj["overall_compliant"]) is not bool or obj["overall_compliant"] != exp["overall_compliant"]:
        errors.append("FAIL: overall_compliant differs.")
    if type(obj["items"]) is not list or obj["items"] != exp["items"]:
        errors.append("FAIL: items differ from expected.")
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
