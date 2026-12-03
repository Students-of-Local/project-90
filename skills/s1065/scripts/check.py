#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DATE_KEYS = ("period_start", "period_end")


def _parse(output: str):
    try:
        return json.loads(output), None
    except (json.JSONDecodeError, ValueError) as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    for key in ("employee", "period_start", "period_end", "discrepancies", "total_reconciled_amount"):
        if key not in obj:
            fixes.append(f"FIX: Missing required key '{key}'.")
    if not isinstance(obj.get("discrepancies", []), list):
        fixes.append("FIX: discrepancies must be an array.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got = json.loads(output)
    exp = case["expected"]
    for key in ("employee", "period_start", "period_end"):
        if not isinstance(got.get(key), str) or got[key] != exp[key]:
            errors.append(f"FAIL: {key} mismatch.")
    if not isinstance(got.get("total_reconciled_amount"), (int, float)) or isinstance(got.get("total_reconciled_amount"), bool):
        errors.append("FAIL: total_reconciled_amount must be a number.")
    elif abs(got["total_reconciled_amount"] - exp["total_reconciled_amount"]) > 0.005:
        errors.append("FAIL: total_reconciled_amount mismatch.")
    if got.get("discrepancies") != exp["discrepancies"]:
        errors.append("FAIL: discrepancies mismatch.")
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
