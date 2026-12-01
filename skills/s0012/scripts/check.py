#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    if set(data.keys()) != {"transactions", "total_over_budget"}:
        fixes.append("FIX: Top-level keys must be exactly transactions and total_over_budget.")
    if not isinstance(data.get("transactions"), list):
        fixes.append("FIX: transactions must be an array.")
    if not isinstance(data.get("total_over_budget"), (int, float)) or isinstance(data.get("total_over_budget"), bool):
        fixes.append("FIX: total_over_budget must be a number.")
    for row in data.get("transactions", []) if isinstance(data.get("transactions"), list) else []:
        if not isinstance(row, dict):
            fixes.append("FIX: Each transaction must be an object.")
            continue
        if not isinstance(row.get("authorized"), bool):
            fixes.append("FIX: authorized must be true or false.")
        if not isinstance(row.get("within_budget"), bool):
            fixes.append("FIX: within_budget must be true or false.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = _parse(output)
    exp = case["expected"]
    if data != exp:
        if len(data["transactions"]) != len(exp["transactions"]):
            errors.append("FAIL: wrong number of transactions.")
        for got, want in zip(data["transactions"], exp["transactions"]):
            for key in ("id", "category", "amount", "authorized", "within_budget"):
                if type(got.get(key)) is not type(want[key]) or got.get(key) != want[key]:
                    errors.append(f"FAIL: transaction {want['id']} field {key} mismatch.")
        if type(data["total_over_budget"]) is not type(exp["total_over_budget"]) or abs(data["total_over_budget"] - exp["total_over_budget"]) >= 0.005:
            errors.append("FAIL: total_over_budget mismatch.")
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
