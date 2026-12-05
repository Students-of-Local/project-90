#!/usr/bin/env python3
"""Deterministic checker for s1378 material requirements and yield."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception as exc:
        return None, [f"FIX: Output is not valid JSON ({exc})."]


def _num_ok(value: Any, expected: float) -> bool:
    if type(value) not in (int, float):
        return False
    tol = 0.005 + 1e-9
    return math.isfinite(value) and abs(float(value) - expected) <= tol


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for key in ("batch_id", "requirements", "yield_percent"):
        if key not in obj:
            fixes.append(f"FIX: Missing key `{key}`.")
    if set(obj.keys()) - {"batch_id", "requirements", "yield_percent"}:
        fixes.append("FIX: Remove keys not in the output skeleton.")
    if not isinstance(obj.get("batch_id"), str):
        fixes.append("FIX: `batch_id` must be a string.")
    if not isinstance(obj.get("requirements"), list):
        fixes.append("FIX: `requirements` must be an array.")
    else:
        for item in obj["requirements"]:
            if not isinstance(item, dict) or set(item.keys()) != {"name", "quantity"}:
                fixes.append("FIX: Each requirement needs exactly `name` and `quantity`.")
                break
            if type(item["quantity"]) not in (int, float):
                fixes.append("FIX: `quantity` must be a number, not a string.")
                break
    if type(obj.get("yield_percent")) not in (int, float):
        fixes.append("FIX: `yield_percent` must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj.get("batch_id") != exp["batch_id"]:
        errors.append("FAIL: batch_id differs from expected.")
    got = obj.get("requirements", [])
    want = exp["requirements"]
    if len(got) != len(want):
        errors.append("FAIL: requirement count differs from expected.")
    else:
        for g, w in zip(got, want):
            if g.get("name") != w["name"]:
                errors.append(f"FAIL: requirement name `{g.get('name')}` differs from `{w['name']}`.")
            if not _num_ok(g.get("quantity"), float(w["quantity"])):
                errors.append(f"FAIL: quantity for `{w['name']}` differs from expected.")
    if not _num_ok(obj.get("yield_percent"), float(exp["yield_percent"])):
        errors.append("FAIL: yield_percent differs from expected.")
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
