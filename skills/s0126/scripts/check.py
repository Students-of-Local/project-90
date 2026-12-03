#!/usr/bin/env python3
"""Two-layer checker for s0126."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["institution", "total_assets", "total_liabilities", "net_interest_income",
        "net_income_before_tax", "balance_sheet_reconciles", "loan_review_status"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc}). Return one JSON object only, no fences."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    if list(obj.keys()) != KEYS:
        fixes.append(f"FIX: Keys must be exactly {KEYS} in that order.")
    for k in ["total_assets", "total_liabilities", "net_interest_income", "net_income_before_tax"]:
        v = obj.get(k)
        if type(v) is not int:
            fixes.append(f"FIX: {k} must be an integer, not a string or float.")
    if obj.get("balance_sheet_reconciles") not in ("yes", "no"):
        fixes.append("FIX: balance_sheet_reconciles must be \"yes\" or \"no\".")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output)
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
    issues = check_runtime(case.get("input"), output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
