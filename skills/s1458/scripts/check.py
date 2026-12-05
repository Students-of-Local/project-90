#!/usr/bin/env python3
"""Deterministic two-layer checker for s1458."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FIELDS = ["driver", "vehicle", "total_hours", "total_cargo_kg", "billed_total", "noncompliant_count"]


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
    fixes = []
    for f in FIELDS:
        if f not in obj:
            fixes.append(f"FIX: Missing field {f}.")
    if isinstance(obj.get("noncompliant_count"), bool) or not isinstance(obj.get("noncompliant_count"), int):
        fixes.append("FIX: noncompliant_count must be an integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for f in ["driver", "vehicle"]:
        if type(obj[f]) is not str or obj[f] != exp[f]:
            errors.append(f"FAIL: {f} mismatch.")
    for f in ["total_hours", "total_cargo_kg", "billed_total"]:
        v = obj[f]
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            errors.append(f"FAIL: {f} must be a number.")
        elif abs(float(v) - float(exp[f])) > 0.005:
            errors.append(f"FAIL: {f} mismatch.")
    if isinstance(obj["noncompliant_count"], bool) or type(obj["noncompliant_count"]) is not int or obj["noncompliant_count"] != exp["noncompliant_count"]:
        errors.append("FAIL: noncompliant_count mismatch.")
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
