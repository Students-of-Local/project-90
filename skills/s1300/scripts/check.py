#!/usr/bin/env python3
"""Two-layer checker for s1300: income eligibility verification."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["applicant_name", "household_size", "gross_annual_income", "income_limit", "verified_income_eligible", "eligibility_status"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Use exactly these keys in this order: " + ", ".join(KEYS) + ".")
    if not isinstance(obj.get("applicant_name"), str):
        fixes.append("FIX: applicant_name must be a string.")
    if type(obj.get("household_size")) is not int:
        fixes.append("FIX: household_size must be an integer.")
    for k in ("gross_annual_income", "income_limit"):
        v = obj.get(k)
        if type(v) not in (int, float):
            fixes.append(f"FIX: {k} must be a number without commas.")
    if type(obj.get("verified_income_eligible")) is not bool:
        fixes.append("FIX: verified_income_eligible must be true or false.")
    if obj.get("eligibility_status") not in ("eligible", "not_eligible"):
        fixes.append("FIX: eligibility_status must be eligible or not_eligible.")
    if not fixes:
        income, limit = obj["gross_annual_income"], obj["income_limit"]
        if obj["verified_income_eligible"] != (income <= limit):
            fixes.append("FIX: verified_income_eligible must be true only when gross_annual_income <= income_limit.")
        want = "eligible" if obj["verified_income_eligible"] else "not_eligible"
        if obj["eligibility_status"] != want:
            fixes.append("FIX: eligibility_status must match verified_income_eligible.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = json.loads(output)
    for k in KEYS:
        ev, gv = exp[k], got[k]
        if type(ev) is not type(gv):
            errors.append(f"FAIL: {k} has wrong type.")
        elif isinstance(ev, float):
            if abs(ev - gv) > 1e-9:
                errors.append(f"FAIL: {k} mismatch.")
        elif ev != gv:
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
