#!/usr/bin/env python3
"""Two-layer checker for s1084."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["customer_name", "account_number", "statement_date", "discrepancy_total", "unpaid_total", "amount_owed", "mailing_method", "mail_date"]
NUM_KEYS = {"discrepancy_total", "unpaid_total", "amount_owed"}
STR_KEYS = {"customer_name", "account_number", "statement_date", "mailing_method", "mail_date"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    fixes = []
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Unexpected key {k}.")
    return obj, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for k in NUM_KEYS:
        if k in obj and (isinstance(obj[k], bool) or not isinstance(obj[k], (int, float))):
            fixes.append(f"FIX: {k} must be a number.")
    for k in STR_KEYS:
        if k in obj and not isinstance(obj[k], str):
            fixes.append(f"FIX: {k} must be a string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        if k in NUM_KEYS:
            if abs(float(obj[k]) - float(exp[k])) > 0.005:
                errors.append(f"FAIL: {k} mismatch.")
        elif obj[k] != exp[k]:
            errors.append(f"FAIL: {k} mismatch.")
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
