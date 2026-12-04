#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = ["system_name", "dc_capacity_kw", "annual_ac_energy_kwh", "capacity_factor_percent", "performance_ratio"]


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    fixes = []
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Use exactly the keys system_name, dc_capacity_kw, annual_ac_energy_kwh, capacity_factor_percent, performance_ratio in that order.")
    if not isinstance(obj.get("system_name"), str):
        fixes.append("FIX: system_name must be a string.")
    for k in KEYS[1:]:
        v = obj.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            fixes.append(f"FIX: {k} must be a finite number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if obj["system_name"] != exp["system_name"]:
        errors.append("FAIL: system_name mismatch.")
    for k in KEYS[1:]:
        tol = 0.051 if k == "performance_ratio" else 0.051
        if abs(float(obj[k]) - float(exp[k])) > tol:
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
