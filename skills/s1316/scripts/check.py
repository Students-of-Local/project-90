#!/usr/bin/env python3
"""Two-layer checker for s1316."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

STEPS = ["Inspect", "Order parts", "Remove component", "Replace component", "Test", "Reassemble", "Road test", "Close out"]


def _num_ok(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=0.004)


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception as exc:
        return None, [f"FIX: Output is not valid JSON ({exc}). Return only one JSON object."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    fixes: list[str] = []
    for key in ["job_id", "parts", "parts_subtotal", "labor_cost", "total_estimate", "work_steps"]:
        if key not in obj:
            fixes.append(f"FIX: Missing key {key}.")
    if fixes:
        return fixes
    if not isinstance(obj["job_id"], str):
        fixes.append("FIX: job_id must be a string.")
    if not isinstance(obj["parts"], list):
        fixes.append("FIX: parts must be an array.")
    else:
        for i, p in enumerate(obj["parts"]):
            if not isinstance(p, dict) or not isinstance(p.get("quantity"), int) or isinstance(p.get("quantity"), bool):
                fixes.append(f"FIX: parts[{i}].quantity must be an integer.")
    if not isinstance(obj["work_steps"], list) or any(s not in STEPS for s in obj["work_steps"]):
        fixes.append("FIX: work_steps must use only the listed step names.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = json.loads(output)
    if got.get("job_id") != exp["job_id"] or type(got.get("job_id")) is not str:
        errors.append("FAIL: job_id differs.")
    if len(got["parts"]) != len(exp["parts"]):
        errors.append("FAIL: parts count differs.")
    else:
        for i, (g, e) in enumerate(zip(got["parts"], exp["parts"])):
            for k in ["part_number", "description"]:
                if g.get(k) != e[k] or type(g.get(k)) is not str:
                    errors.append(f"FAIL: parts[{i}].{k} differs.")
            if type(g.get("quantity")) is not int or g.get("quantity") != e["quantity"]:
                errors.append(f"FAIL: parts[{i}].quantity differs.")
            if not _num_ok(g.get("line_cost"), e["line_cost"]):
                errors.append(f"FAIL: parts[{i}].line_cost differs.")
    for k in ["parts_subtotal", "labor_cost", "total_estimate"]:
        if not _num_ok(got.get(k), exp[k]):
            errors.append(f"FAIL: {k} differs.")
    if got.get("work_steps") != exp["work_steps"]:
        errors.append("FAIL: work_steps differ.")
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
