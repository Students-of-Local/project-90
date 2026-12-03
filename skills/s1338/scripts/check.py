#!/usr/bin/env python3
"""Deterministic two-layer checker for skill s1338.

Layer 1 (check_runtime): sees only case input and candidate output.
Layer 2 (check_grade): adds hidden checks against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = ["customer", "equipment", "repair_performed", "total_labor_hours", "parts_used"]
PART_KEYS = ["part_name", "quantity", "line_total"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _is_int(v: Any) -> bool:
    return type(v) is int


def _is_num(v: Any) -> bool:
    return type(v) in (int, float) and math.isfinite(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    for k in REQUIRED_KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    for k in obj:
        if k not in REQUIRED_KEYS:
            fixes.append(f"FIX: Remove unexpected key {k}.")
    if fixes:
        return fixes
    for k in ("customer", "equipment", "repair_performed"):
        if type(obj[k]) is not str:
            fixes.append(f"FIX: {k} must be a string.")
    if not _is_num(obj["total_labor_hours"]):
        fixes.append("FIX: total_labor_hours must be a number.")
    if not isinstance(obj["parts_used"], list):
        fixes.append("FIX: parts_used must be an array.")
        return fixes
    for i, p in enumerate(obj["parts_used"]):
        if not isinstance(p, dict):
            fixes.append(f"FIX: parts_used[{i}] must be an object.")
            continue
        for k in PART_KEYS:
            if k not in p:
                fixes.append(f"FIX: parts_used[{i}] missing {k}.")
        for k in p:
            if k not in PART_KEYS:
                fixes.append(f"FIX: parts_used[{i}] remove unexpected key {k}.")
        if "part_name" in p and type(p["part_name"]) is not str:
            fixes.append(f"FIX: parts_used[{i}].part_name must be a string.")
        if "quantity" in p and not _is_int(p["quantity"]):
            fixes.append(f"FIX: parts_used[{i}].quantity must be an integer.")
        if "line_total" in p and not _is_num(p["line_total"]):
            fixes.append(f"FIX: parts_used[{i}].line_total must be a number.")
    return fixes


def _close(a: float, b: float) -> bool:
    return abs(a - b) < 0.005


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj["customer"] != exp["customer"]:
        errors.append("FAIL: customer mismatch.")
    if obj["equipment"] != exp["equipment"]:
        errors.append("FAIL: equipment mismatch.")
    if obj["repair_performed"] != exp["repair_performed"]:
        errors.append("FAIL: repair_performed mismatch.")
    if not _close(float(obj["total_labor_hours"]), float(exp["total_labor_hours"])):
        errors.append("FAIL: total_labor_hours mismatch.")
    got_parts = obj["parts_used"]
    exp_parts = exp["parts_used"]
    if len(got_parts) != len(exp_parts):
        errors.append("FAIL: parts_used length mismatch.")
    else:
        for i, (g, e) in enumerate(zip(got_parts, exp_parts)):
            if g["part_name"] != e["part_name"]:
                errors.append(f"FAIL: parts_used[{i}].part_name mismatch.")
            if g["quantity"] != e["quantity"] or type(g["quantity"]) is not int:
                errors.append(f"FAIL: parts_used[{i}].quantity mismatch.")
            if not _close(float(g["line_total"]), float(e["line_total"])):
                errors.append(f"FAIL: parts_used[{i}].line_total mismatch.")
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
