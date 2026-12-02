#!/usr/bin/env python3
"""Checker for s1223 payroll entry."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["employee_name", "employee_id", "pay_type", "annual_pay", "filing_status",
        "allowances", "health_plan", "retirement_pct", "direct_deposit_account", "start_date"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    errs = []
    for k in KEYS:
        if k not in obj:
            errs.append(f"FIX: Missing key {k}.")
    for k in obj:
        if k not in KEYS:
            errs.append(f"FIX: Unexpected key {k}.")
    return obj, errs


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    if not isinstance(obj["allowances"], int) or isinstance(obj["allowances"], bool):
        return ["FIX: allowances must be an integer."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errs = check_runtime(case.get("input"), output)
    if errs:
        return errs
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if type(ev) is not type(ov) or ev != ov:
                return [f"FAIL: {k} mismatch."]
        elif isinstance(ev, (int, float)):
            if not isinstance(ov, (int, float)) or isinstance(ov, bool):
                return [f"FAIL: {k} wrong type."]
            if abs(float(ev) - float(ov)) > 1e-6:
                return [f"FAIL: {k} value mismatch."]
        else:
            if type(ev) is not type(ov) or ev != ov:
                return [f"FAIL: {k} mismatch."]
    return []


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
