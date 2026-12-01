#!/usr/bin/env python3
"""Two-layer checker for s0116."""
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
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != {"adjusted_value", "endorsements"}:
        fixes.append("FIX: Output must have exactly the keys adjusted_value and endorsements.")
    av = obj.get("adjusted_value")
    if not (isinstance(av, (int, float)) and not isinstance(av, bool)):
        fixes.append("FIX: adjusted_value must be a number.")
    if not isinstance(obj.get("endorsements"), list) or not all(isinstance(x, str) for x in obj.get("endorsements", [])):
        fixes.append("FIX: endorsements must be a list of strings.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj["adjusted_value"]) is not type(exp["adjusted_value"]) and not (
        isinstance(obj["adjusted_value"], (int, float)) and isinstance(exp["adjusted_value"], (int, float))
    ):
        errors.append("FAIL: adjusted_value wrong type.")
    if abs(float(obj["adjusted_value"]) - float(exp["adjusted_value"])) >= 0.005:
        errors.append("FAIL: adjusted_value differs from expected.")
    if obj["endorsements"] != exp["endorsements"]:
        errors.append("FAIL: endorsements differ from expected.")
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
