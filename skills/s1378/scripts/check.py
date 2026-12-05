#!/usr/bin/env python3
"""Two-layer checker for s1378: material requirement or yield."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

VALID_TYPES = {"requirement", "yield"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output bare JSON."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    expected_keys = {"batch_id", "calc_type", "value_kg"}
    if set(obj.keys()) != expected_keys:
        fixes.append("FIX: Output must have exactly the keys batch_id, calc_type, value_kg.")
    if obj.get("calc_type") not in VALID_TYPES:
        fixes.append("FIX: calc_type must be \"requirement\" or \"yield\".")
    v = obj.get("value_kg")
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
        fixes.append("FIX: value_kg must be a finite number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    if not isinstance(obj.get("batch_id"), str) or obj["batch_id"] != exp["batch_id"]:
        errors.append("FAIL: batch_id mismatch.")
    if not isinstance(obj.get("calc_type"), str) or obj["calc_type"] != exp["calc_type"]:
        errors.append("FAIL: calc_type mismatch.")
    got = obj.get("value_kg")
    want = exp["value_kg"]
    if isinstance(got, bool) or not isinstance(got, (int, float)):
        errors.append("FAIL: value_kg must be a number.")
    elif abs(float(got) - float(want)) > 0.005:
        errors.append(f"FAIL: value_kg {got} differs from expected {want}.")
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
