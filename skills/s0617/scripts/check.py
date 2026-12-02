#!/usr/bin/env python3
"""Deterministic two-layer checker for skill s0617."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["branch", "checkouts", "returns", "overdue_items", "items_in_repair", "equipment_loans", "status"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Keys must be exactly " + ", ".join(KEYS) + " in that order.")
    for k in ["checkouts", "returns", "overdue_items", "items_in_repair", "equipment_loans"]:
        v = obj.get(k)
        if type(v) is not int:
            fixes.append(f"FIX: {k} must be an integer.")
    if obj.get("status") not in ("open", "closed"):
        fixes.append("FIX: status must be exactly open or closed.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: {k} has wrong JSON type.")
        elif obj[k] != exp[k]:
            errors.append(f"FAIL: {k} expected {exp[k]!r} got {obj[k]!r}.")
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
