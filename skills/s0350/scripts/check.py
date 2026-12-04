#!/usr/bin/env python3
"""Deterministic two-layer checker for s0350."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["site", "month", "availability_percent", "meets_target",
        "incident_rate_per_100_devices", "bandwidth_utilization_percent"]


def _parse(output: str):
    try:
        return json.loads(output), []
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg}). Return one JSON object only."]


def _num_ok(value: Any, expected: float) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return abs(float(value) - float(expected)) < 0.005


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != set(KEYS):
        fixes.append(f"FIX: Output must have exactly the keys {KEYS}.")
    if obj.get("meets_target") not in ("yes", "no"):
        fixes.append("FIX: meets_target must be \"yes\" or \"no\".")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if not isinstance(obj.get("site"), str) or obj["site"] != exp["site"]:
        errors.append("FAIL: site mismatch.")
    if not isinstance(obj.get("month"), str) or obj["month"] != exp["month"]:
        errors.append("FAIL: month mismatch.")
    for k in ("availability_percent", "incident_rate_per_100_devices", "bandwidth_utilization_percent"):
        if not _num_ok(obj.get(k), exp[k]):
            errors.append(f"FAIL: {k} mismatch.")
    if obj.get("meets_target") != exp["meets_target"]:
        errors.append("FAIL: meets_target mismatch.")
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
