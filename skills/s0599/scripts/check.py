#!/usr/bin/env python3
"""Deterministic two-layer checker for s0599."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["instrument", "jurisdiction", "section_label", "effective_year", "coverage_limit", "exclusions", "holding"]
HOLDINGS = {"applies", "does_not_apply", "partial"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output.strip())
    except Exception:
        return None, ["FIX: Output must be a single valid JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    fixes: list[str] = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the seven keys: " + ", ".join(KEYS) + ".")
    return obj, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if not isinstance(obj.get("effective_year"), int) or isinstance(obj.get("effective_year"), bool):
        fixes.append("FIX: effective_year must be an integer.")
    cl = obj.get("coverage_limit")
    if not isinstance(cl, (int, float)) or isinstance(cl, bool):
        fixes.append("FIX: coverage_limit must be a number.")
    if not isinstance(obj.get("exclusions"), list):
        fixes.append("FIX: exclusions must be an array of strings.")
    if obj.get("holding") not in HOLDINGS:
        fixes.append("FIX: holding must be applies, does_not_apply, or partial.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: {k} has wrong type.")
            continue
        if isinstance(exp[k], float):
            if abs(obj[k] - exp[k]) > 1e-6:
                errors.append(f"FAIL: {k} differs.")
        elif obj[k] != exp[k]:
            errors.append(f"FAIL: {k} differs.")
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
