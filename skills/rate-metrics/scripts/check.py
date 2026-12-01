#!/usr/bin/env python3
"""Two-layer checker for rate-metrics.

Layer 1 (check_runtime): sees only the input and the candidate output.
Layer 2 (check_grade): adds hidden checks against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

METRICS = {"on_time_delivery_rate", "fill_rate", "inventory_turns", "defect_percentage", "average"}
UNITS = {"percent", "times", "units"}
UNIT_FOR = {
    "on_time_delivery_rate": "percent",
    "fill_rate": "percent",
    "defect_percentage": "percent",
    "inventory_turns": "times",
    "average": "units",
}
KEYS = {"metric", "value", "unit"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output.strip()), []
    except (json.JSONDecodeError, ValueError):
        return None, ["FIX: Output must be a single JSON object with no prose or code fences."]


def _shape_issues(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    extra = set(obj) - KEYS
    missing = KEYS - set(obj)
    if missing:
        fixes.append(f"FIX: Missing keys: {sorted(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected keys: {sorted(extra)}.")
    if "metric" in obj and obj["metric"] not in METRICS:
        fixes.append("FIX: metric must be one of the listed metric names.")
    if "unit" in obj and obj["unit"] not in UNITS:
        fixes.append("FIX: unit must be percent, times or units.")
    if "value" in obj:
        v = obj["value"]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            fixes.append("FIX: value must be a finite JSON number, not a string or boolean.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes = _shape_issues(obj)
    if fixes:
        return fixes
    if UNIT_FOR[obj["metric"]] != obj["unit"]:
        fixes.append(f"FIX: unit for {obj['metric']} must be {UNIT_FOR[obj['metric']]}.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if type(obj["metric"]) is not type(exp["metric"]) or obj["metric"] != exp["metric"]:
        errors.append("FAIL: metric differs from expected.")
    if type(obj["unit"]) is not type(exp["unit"]) or obj["unit"] != exp["unit"]:
        errors.append("FAIL: unit differs from expected.")
    ev = float(exp["value"])
    tol = 0.005
    ov = obj["value"]
    if isinstance(ov, bool) or not isinstance(ov, (int, float)) or abs(float(ov) - ev) > tol:
        errors.append("FAIL: value differs from expected beyond rounding tolerance.")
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
