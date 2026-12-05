#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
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
        return ["FIX: Output must be a single JSON object with no code fences."]
    for k in ("store", "purchases", "sales", "requisitions"):
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    for k in ("purchases", "sales", "requisitions"):
        v = obj.get(k)
        if not isinstance(v, dict):
            fixes.append(f"FIX: {k} must be an object with count, units, amount.")
            continue
        if not isinstance(v.get("count"), int) or isinstance(v.get("count"), bool):
            fixes.append(f"FIX: {k}.count must be an integer.")
        if not isinstance(v.get("units"), int) or isinstance(v.get("units"), bool):
            fixes.append(f"FIX: {k}.units must be an integer.")
        a = v.get("amount")
        if not isinstance(a, (int, float)) or isinstance(a, bool) or not math.isfinite(a):
            fixes.append(f"FIX: {k}.amount must be a finite number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if obj.get("store") != exp["store"]:
        errors.append("FAIL: store differs.")
    for k in ("purchases", "sales", "requisitions"):
        for f in ("count", "units"):
            if type(obj[k][f]) is not int or obj[k][f] != exp[k][f]:
                errors.append(f"FAIL: {k}.{f} differs.")
        if type(obj[k]["amount"]) not in (int, float) or abs(obj[k]["amount"] - exp[k]["amount"]) > 1e-6:
            errors.append(f"FAIL: {k}.amount differs.")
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
