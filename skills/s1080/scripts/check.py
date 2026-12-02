#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output)
    except (ValueError, TypeError):
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object with keys account_number, balance, next_due_date, status."]
    for key in ("account_number", "balance", "next_due_date", "status"):
        if key not in obj:
            fixes.append(f"FIX: Missing key '{key}'.")
    if isinstance(obj.get("balance"), bool) or not isinstance(obj.get("balance"), (int, float)):
        fixes.append("FIX: balance must be a JSON number.")
    if obj.get("status") not in ("current", "delinquent", "paid_off"):
        fixes.append("FIX: status must be one of current, delinquent, paid_off.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = _parse(output)
    if type(obj.get("account_number")) is not str or obj["account_number"] != exp["account_number"]:
        errors.append("FAIL: account_number wrong.")
    bal = obj.get("balance")
    if type(bal) not in (int, float) or abs(bal - exp["balance"]) >= 0.005:
        errors.append("FAIL: balance wrong.")
    if type(obj.get("next_due_date")) is not str or obj["next_due_date"] != exp["next_due_date"]:
        errors.append("FAIL: next_due_date wrong.")
    if type(obj.get("status")) is not str or obj["status"] != exp["status"]:
        errors.append("FAIL: status wrong.")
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
