#!/usr/bin/env python3
"""Two-layer checker for s1485: carrier rule compliance."""
from __future__ import annotations

import json
import math
import sys
from typing import Any

GAPS = {"none", "missing_element", "below_minimum", "wrong_frequency", "no_documented_testing"}
KINDS = {"operating_rule", "qualification_guideline", "training_program", "testing_program"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception as exc:
        return None, [f"FIX: Output is not valid JSON ({exc})."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for key in ("item_name", "item_kind", "overall_status", "requirements"):
        if key not in obj:
            fixes.append(f"FIX: Missing key '{key}'.")
    if obj.get("item_kind") not in KINDS:
        fixes.append("FIX: item_kind must be one of the four allowed kinds.")
    if obj.get("overall_status") not in ("compliant", "non_compliant"):
        fixes.append("FIX: overall_status must be compliant or non_compliant.")
    reqs = obj.get("requirements")
    if not isinstance(reqs, list):
        fixes.append("FIX: requirements must be an array.")
    else:
        for i, r in enumerate(reqs):
            if not isinstance(r, dict):
                fixes.append(f"FIX: requirements[{i}] must be an object.")
                continue
            if r.get("gap") not in GAPS:
                fixes.append(f"FIX: requirements[{i}].gap is not an allowed value.")
            if r.get("status") not in ("met", "not_met"):
                fixes.append(f"FIX: requirements[{i}].status must be met or not_met.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output)
    if type(obj["item_name"]) is not str or obj["item_name"] != exp["item_name"]:
        errors.append("FAIL: item_name mismatch.")
    if obj["item_kind"] != exp["item_kind"]:
        errors.append("FAIL: item_kind mismatch.")
    if obj["overall_status"] != exp["overall_status"]:
        errors.append("FAIL: overall_status mismatch.")
    got = obj["requirements"]
    want = exp["requirements"]
    if type(got) is not list or len(got) != len(want):
        errors.append("FAIL: requirements length mismatch.")
        return errors
    for g, w in zip(got, want):
        if type(g) is not dict:
            errors.append("FAIL: requirement entry is not an object.")
            continue
        if type(g.get("requirement_id")) is not str or g["requirement_id"] != w["requirement_id"]:
            errors.append(f"FAIL: requirement_id mismatch at {w['requirement_id']}.")
        if g.get("status") != w["status"]:
            errors.append(f"FAIL: status mismatch at {w['requirement_id']}.")
        if g.get("gap") != w["gap"]:
            errors.append(f"FAIL: gap mismatch at {w['requirement_id']}.")
    return errors


def main() -> int:
    import argparse
    from pathlib import Path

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
