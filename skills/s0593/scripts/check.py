#!/usr/bin/env python3
"""Deterministic two-layer checker for s0593."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REC = ("ACCEPT", "REJECT")
BASIS = ("statute", "regulation", "policy", "precedent")
REASONS = (
    "meets_all_criteria", "fails_eligibility", "untimely_filing", "amount_exceeds_limit",
    "insufficient_documentation", "settlement_within_authority", "settlement_outside_authority",
)
KEYS = ("recommendation", "claim_id", "basis", "reason")


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys recommendation, claim_id, basis, reason.")
    if obj.get("recommendation") not in REC:
        fixes.append("FIX: recommendation must be ACCEPT or REJECT.")
    if obj.get("basis") not in BASIS:
        fixes.append("FIX: basis must be statute, regulation, policy or precedent.")
    if obj.get("reason") not in REASONS:
        fixes.append("FIX: reason must be one of the listed reason values.")
    return fixes


def _same_type(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b)
    return type(a) is type(b)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for key in KEYS:
        if key not in obj or not _same_type(obj[key], exp.get(key)):
            errors.append(f"FAIL: field {key} has wrong type or is missing.")
        elif obj[key] != exp[key]:
            errors.append(f"FAIL: field {key} differs from expected.")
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
