#!/usr/bin/env python3
"""Two-layer checker for s1261 credit approval decisions."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REASONS = {
    "meets_standard", "late_payments_exceed_limit", "missed_payments_exceed_limit",
    "utilization_too_high", "insufficient_history", "derogatory_marks_present",
}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except (json.JSONDecodeError, ValueError):
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != {"customer_name", "decision", "reason"}:
        fixes.append("FIX: Use exactly the keys customer_name, decision, reason.")
    if obj.get("decision") not in ("approve", "deny"):
        fixes.append("FIX: decision must be approve or deny.")
    if obj.get("reason") not in REASONS:
        fixes.append("FIX: reason must be one of the listed reason values.")
    if (obj.get("decision") == "approve") != (obj.get("reason") == "meets_standard"):
        fixes.append("FIX: approve pairs with meets_standard; deny pairs with a denial reason.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for key in ("customer_name", "decision", "reason"):
        if type(obj[key]) is not type(exp[key]) or obj[key] != exp[key]:
            errors.append(f"FAIL: {key} expected {exp[key]!r}, got {obj[key]!r}.")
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
