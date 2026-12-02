#!/usr/bin/env python3
"""Checker for s0854: MRI order confirmation."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FIELDS = [
    "patient_id",
    "exam_type",
    "body_region",
    "contrast_required",
    "order_complete",
    "safety_screen_status",
    "confirmation_status",
]
SAFETY = {"cleared", "needs_review", "contraindicated"}
STATUS = {"confirmed", "hold", "rejected"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        data = json.loads(output)
    except json.JSONDecodeError:
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be a JSON object."]
    issues = []
    for key in FIELDS:
        if key not in data:
            issues.append(f"FIX: Missing key {key}.")
    for key in data:
        if key not in FIELDS:
            issues.append(f"FIX: Unexpected key {key}.")
    return data, issues


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, issues = _parse(output)
    if data is None:
        return issues
    for key in ("contrast_required", "order_complete"):
        if key in data and not isinstance(data[key], bool):
            issues.append(f"FIX: {key} must be a JSON boolean.")
    if data.get("safety_screen_status") not in SAFETY:
        issues.append("FIX: safety_screen_status must be cleared, needs_review, or contraindicated.")
    if data.get("confirmation_status") not in STATUS:
        issues.append("FIX: confirmation_status must be confirmed, hold, or rejected.")
    return issues


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    exp = case["expected"]
    for key in FIELDS:
        if type(data[key]) is not type(exp[key]) or data[key] != exp[key]:
            errors.append(f"FAIL: {key} expected {exp[key]!r} got {data[key]!r}.")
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
