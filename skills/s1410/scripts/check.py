#!/usr/bin/env python3
"""Checker for s1410: work order specifications and operation sequence."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["wo_number", "lot_id", "product", "target_thickness_nm", "target_resistivity_ohm_cm", "operations"]
OP_KEYS = ["step_no", "operation", "tool", "setpoint", "unit", "duration_min", "precedes_check"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc}). Return one JSON object only, no fences."


def _num_eq(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    tol = max(abs(b) * 1e-9, 1e-9)
    return math.isclose(float(a), float(b), rel_tol=0, abs_tol=tol)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    for k in REQUIRED:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    extra = set(obj) - set(REQUIRED)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    ops = obj.get("operations")
    if not isinstance(ops, list):
        fixes.append("FIX: operations must be an array.")
    else:
        for i, op in enumerate(ops):
            if not isinstance(op, dict):
                fixes.append(f"FIX: operations[{i}] must be an object.")
                continue
            if set(op) != set(OP_KEYS):
                fixes.append(f"FIX: operations[{i}] must have exactly keys {OP_KEYS}.")
            if op.get("precedes_check") not in ("yes", "no"):
                fixes.append(f"FIX: operations[{i}].precedes_check must be \"yes\" or \"no\".")
            if not isinstance(op.get("step_no"), int) or isinstance(op.get("step_no"), bool):
                fixes.append(f"FIX: operations[{i}].step_no must be an integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got = json.loads(output)
    exp = case["expected"]
    for k in REQUIRED:
        if k == "operations":
            continue
        if type(got[k]) is not type(exp[k]):
            errors.append(f"FAIL: {k} has wrong type.")
        elif isinstance(exp[k], (int, float)):
            if not _num_eq(got[k], exp[k]):
                errors.append(f"FAIL: {k} expected {exp[k]} got {got[k]}.")
        elif got[k] != exp[k]:
            errors.append(f"FAIL: {k} expected {exp[k]!r} got {got[k]!r}.")
    if len(got["operations"]) != len(exp["operations"]):
        errors.append("FAIL: operations count mismatch.")
    else:
        for i, (g, e) in enumerate(zip(got["operations"], exp["operations"])):
            for k in OP_KEYS:
                if type(g.get(k)) is not type(e[k]):
                    errors.append(f"FAIL: operations[{i}].{k} wrong type.")
                elif isinstance(e[k], (int, float)) and not isinstance(e[k], bool):
                    if not _num_eq(g.get(k), e[k]):
                        errors.append(f"FAIL: operations[{i}].{k} mismatch.")
                elif g.get(k) != e[k]:
                    errors.append(f"FAIL: operations[{i}].{k} mismatch.")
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
