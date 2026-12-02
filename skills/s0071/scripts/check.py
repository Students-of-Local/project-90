#!/usr/bin/env python3
"""Two-layer checker for s0071."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

FIELDS = ["period", "preventive_maintenance_cost", "repair_cost", "total_cost", "currency"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except json.JSONDecodeError as exc:
        return None, f"FIX: Output is not valid JSON ({exc.msg})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != set(FIELDS):
        fixes.append("FIX: Output must have exactly the keys period, preventive_maintenance_cost, repair_cost, total_cost, currency.")
    for k in ("preventive_maintenance_cost", "repair_cost", "total_cost"):
        v = obj.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            fixes.append(f"FIX: {k} must be a number.")
    if obj.get("currency") != "USD":
        fixes.append("FIX: currency must be the string \"USD\".")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if not isinstance(obj.get("period"), str) or obj["period"] != exp["period"]:
        errors.append("FAIL: period mismatch.")
    for k in ("preventive_maintenance_cost", "repair_cost", "total_cost"):
        tol = 0.005
        if not math.isclose(float(obj[k]), float(exp[k]), abs_tol=tol):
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
