#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED = {"risk_disclosure", "performance_disclaimer", "fee_disclosure"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != {"fund_name", "compliant", "missing_elements", "excess_return_pct"}:
        fixes.append("FIX: Output must have exactly the keys fund_name, compliant, missing_elements, excess_return_pct.")
    if obj.get("compliant") not in ("yes", "no"):
        fixes.append("FIX: compliant must be \"yes\" or \"no\".")
    me = obj.get("missing_elements")
    if not isinstance(me, list) or any(not isinstance(x, str) or x not in ALLOWED for x in me):
        fixes.append("FIX: missing_elements must be an array of allowed element names.")
    if not isinstance(obj.get("excess_return_pct"), (int, float)) or isinstance(obj.get("excess_return_pct"), bool):
        fixes.append("FIX: excess_return_pct must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj["fund_name"] != exp["fund_name"]:
        errors.append("FAIL: fund_name mismatch.")
    if obj["compliant"] != exp["compliant"]:
        errors.append("FAIL: compliant mismatch.")
    if sorted(obj["missing_elements"]) != sorted(exp["missing_elements"]):
        errors.append("FAIL: missing_elements mismatch.")
    if abs(float(obj["excess_return_pct"]) - float(exp["excess_return_pct"])) > 0.05:
        errors.append("FAIL: excess_return_pct mismatch.")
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
