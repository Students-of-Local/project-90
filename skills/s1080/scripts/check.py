#!/usr/bin/env python3
"""Two-layer checker for s1080 loan record maintenance."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ("customer_name", "outstanding_balance", "payments_remaining", "status")
STATUSES = {"current", "late", "paid_off"}


def _parse(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    try:
        data = json.loads(output)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg})."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be a JSON object."]
    issues: list[str] = []
    for k in KEYS:
        if k not in data:
            issues.append(f"FIX: Missing key `{k}`.")
    for k in data:
        if k not in KEYS:
            issues.append(f"FIX: Unexpected key `{k}`.")
    return data, issues


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, issues = _parse(output)
    if data is None:
        return issues
    if not isinstance(data.get("customer_name"), str):
        issues.append("FIX: `customer_name` must be a string.")
    if not isinstance(data.get("payments_remaining"), int) or isinstance(data.get("payments_remaining"), bool):
        issues.append("FIX: `payments_remaining` must be an integer.")
    if not isinstance(data.get("outstanding_balance"), (int, float)) or isinstance(data.get("outstanding_balance"), bool):
        issues.append("FIX: `outstanding_balance` must be a number.")
    if data.get("status") not in STATUSES:
        issues.append("FIX: `status` must be one of current, late, paid_off.")
    return issues


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    issues = check_runtime(case["input"], output)
    if issues:
        return issues
    data = json.loads(output)
    exp = case["expected"]
    if type(data["customer_name"]) is not str or data["customer_name"] != exp["customer_name"]:
        issues.append("FAIL: customer_name mismatch.")
    if type(data["payments_remaining"]) is not int or data["payments_remaining"] != exp["payments_remaining"]:
        issues.append("FAIL: payments_remaining mismatch.")
    if type(data["status"]) is not str or data["status"] != exp["status"]:
        issues.append("FAIL: status mismatch.")
    if not isinstance(data["outstanding_balance"], (int, float)) or isinstance(data["outstanding_balance"], bool) \
            or abs(float(data["outstanding_balance"]) - float(exp["outstanding_balance"])) > 0.005:
        issues.append("FAIL: outstanding_balance mismatch.")
    return issues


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
