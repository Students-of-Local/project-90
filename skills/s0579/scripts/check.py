#!/usr/bin/env python3
"""Two-layer checker for s0579: eligibility for financial assistance."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REASONS = {"income_at_or_below_limit", "income_above_limit"}
KEYS = ["eligible", "monthly_income", "income_limit", "reason"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single JSON object with no fences or prose."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be a JSON object."]
    return data, []


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, fixes = _parse(output)
    if data is None:
        return fixes
    if set(data.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys eligible, monthly_income, income_limit, reason.")
    if not isinstance(data.get("eligible"), bool):
        fixes.append("FIX: eligible must be the JSON boolean true or false.")
    if not _is_num(data.get("monthly_income")):
        fixes.append("FIX: monthly_income must be a JSON number.")
    if not _is_num(data.get("income_limit")):
        fixes.append("FIX: income_limit must be a JSON number.")
    if data.get("reason") not in REASONS:
        fixes.append("FIX: reason must be income_at_or_below_limit or income_above_limit.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output.strip())
    exp = case["expected"]
    if type(data["eligible"]) is not type(exp["eligible"]) or data["eligible"] != exp["eligible"]:
        errors.append("FAIL: eligible differs from expected.")
    for k in ("monthly_income", "income_limit"):
        if not _is_num(data[k]) or abs(float(data[k]) - float(exp[k])) >= 1e-9:
            errors.append(f"FAIL: {k} differs from expected.")
    if data["reason"] != exp["reason"]:
        errors.append("FAIL: reason differs from expected.")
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
