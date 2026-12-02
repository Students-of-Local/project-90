#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output), []
    except Exception:
        return None, ["FIX: Output must be a single valid JSON object with no prose or fences."]


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    for k in ("department", "payroll_remaining", "transactions"):
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    if fixes:
        return fixes
    if not isinstance(obj["department"], str):
        fixes.append("FIX: 'department' must be a string.")
    if not _is_int(obj["payroll_remaining"]):
        fixes.append("FIX: 'payroll_remaining' must be an integer.")
    if not isinstance(obj["transactions"], list):
        fixes.append("FIX: 'transactions' must be an array.")
    else:
        for i, t in enumerate(obj["transactions"]):
            if not isinstance(t, dict):
                fixes.append(f"FIX: transactions[{i}] must be an object.")
                continue
            if t.get("authorized") not in ("yes", "no"):
                fixes.append(f"FIX: transactions[{i}].authorized must be 'yes' or 'no'.")
            if t.get("budget_line") not in ("within", "over"):
                fixes.append(f"FIX: transactions[{i}].budget_line must be 'within' or 'over'.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = json.loads(output)
    if got["department"] != exp["department"]:
        errors.append("FAIL: department mismatch.")
    if got["payroll_remaining"] != exp["payroll_remaining"]:
        errors.append("FAIL: payroll_remaining mismatch.")
    if got["transactions"] != exp["transactions"]:
        errors.append("FAIL: transactions mismatch.")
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
