#!/usr/bin/env python3
"""Two-layer checker for s0577."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TYPES = {"customer": str, "station": str, "request_type": str, "record_count": int, "mean_value": float}
ENUM = {"streamflow", "precipitation", "groundwater"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    for key in TYPES:
        if key not in obj:
            fixes.append(f"FIX: Missing field {key}.")
    extra = set(obj) - set(TYPES)
    for key in sorted(extra):
        fixes.append(f"FIX: Remove unknown field {key}.")
    if obj.get("request_type") not in ENUM:
        fixes.append("FIX: request_type must be streamflow, precipitation, or groundwater.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for key, typ in TYPES.items():
        val = obj[key]
        if typ is int:
            if type(val) is not int or val != exp[key]:
                errors.append(f"FAIL: {key} wrong.")
        elif typ is float:
            if type(val) not in (int, float) or isinstance(val, bool):
                errors.append(f"FAIL: {key} must be a number.")
            elif not math.isclose(float(val), float(exp[key]), abs_tol=0.005):
                errors.append(f"FAIL: {key} wrong.")
        else:
            if type(val) is not str or val != exp[key]:
                errors.append(f"FAIL: {key} wrong.")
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
