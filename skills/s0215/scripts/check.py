#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"paid_in_full", "partially_paid", "unpaid"}
TYPES = {"business_permit", "professional_license", "trade_license", "alcohol_license"}
TOL = 0.005


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        data = json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be a JSON object."]
    return data, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, fixes = _parse(output)
    if data is None:
        return fixes
    required = ["applicant", "license_type", "fee_due", "amount_paid", "balance_due", "collection_status"]
    for k in required:
        if k not in data:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in data:
        if k not in required:
            fixes.append(f"FIX: Remove unexpected key '{k}'.")
    if data.get("license_type") not in TYPES:
        fixes.append("FIX: license_type must be one of the allowed license type values.")
    if data.get("collection_status") not in STATUSES:
        fixes.append("FIX: collection_status must be paid_in_full, partially_paid, or unpaid.")
    for k in ("fee_due", "amount_paid", "balance_due"):
        v = data.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            fixes.append(f"FIX: {k} must be a JSON number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    data = json.loads(output)
    if type(data.get("applicant")) is not str or data["applicant"] != exp["applicant"]:
        errors.append("FAIL: applicant mismatch.")
    if type(data.get("license_type")) is not str or data["license_type"] != exp["license_type"]:
        errors.append("FAIL: license_type mismatch.")
    if type(data.get("collection_status")) is not str or data["collection_status"] != exp["collection_status"]:
        errors.append("FAIL: collection_status mismatch.")
    for k in ("fee_due", "amount_paid", "balance_due"):
        v = data.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or abs(float(v) - float(exp[k])) > TOL:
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
