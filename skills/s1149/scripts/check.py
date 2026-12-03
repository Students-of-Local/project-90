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
    except Exception as e:
        return None, f"FIX: Output is not valid JSON ({e})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if not isinstance(obj.get("drawers"), list):
        fixes.append("FIX: 'drawers' must be an array.")
    if not isinstance(obj.get("deposit_total"), (int, float)) or isinstance(obj.get("deposit_total"), bool):
        fixes.append("FIX: 'deposit_total' must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if set(obj.keys()) != set(exp.keys()):
        return ["FAIL: top-level keys differ."]
    if not isinstance(obj["deposit_total"], (int, float)) or abs(float(obj["deposit_total"]) - float(exp["deposit_total"])) > 0.005:
        errors.append("FAIL: deposit_total mismatch.")
    if len(obj["drawers"]) != len(exp["drawers"]):
        return errors + ["FAIL: drawer count mismatch."]
    for got, want in zip(obj["drawers"], exp["drawers"]):
        if set(got.keys()) != set(want.keys()):
            errors.append("FAIL: drawer keys differ.")
            continue
        if got["drawer"] != want["drawer"]:
            errors.append("FAIL: drawer name mismatch.")
        if got["status"] != want["status"]:
            errors.append("FAIL: status mismatch.")
        for k in ("assigned", "counted", "deposit"):
            if not isinstance(got[k], (int, float)) or abs(float(got[k]) - float(want[k])) > 0.005:
                errors.append(f"FAIL: {k} mismatch.")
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
