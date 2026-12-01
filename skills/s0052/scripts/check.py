#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

FIELDS = ["currency", "total_planned", "total_disbursed", "remaining_balance", "percent_used"]
CURRENCIES = {"USD", "EUR", "GBP"}


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc}). Return only the JSON object."


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in FIELDS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in obj:
        if k not in FIELDS:
            fixes.append(f"FIX: Remove unexpected key '{k}'.")
    if "currency" in obj and (not isinstance(obj["currency"], str) or obj["currency"] not in CURRENCIES):
        fixes.append("FIX: currency must be one of USD, EUR, GBP as a string.")
    for k in FIELDS[1:]:
        if k in obj and not _is_num(obj[k]):
            fixes.append(f"FIX: '{k}' must be a JSON number, not a string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if obj["currency"] != exp["currency"] or not isinstance(obj["currency"], str):
        errors.append("FAIL: currency mismatch.")
    for k in FIELDS[1:]:
        tol = 0.005 if k == "percent_used" else 0.0005
        if not _is_num(obj[k]) or abs(float(obj[k]) - float(exp[k])) > tol:
            errors.append(f"FAIL: {k} mismatch (got {obj[k]!r}, expected {exp[k]!r}).")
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
