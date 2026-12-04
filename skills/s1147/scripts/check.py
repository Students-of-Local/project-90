#!/usr/bin/env python3
"""Two-layer checker for s1147.

Layer 1 (check_runtime) sees only the input and the output and gives rule-based FIX lines.
Layer 2 (check_grade) compares the output to the hidden expected answer.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["patron_name", "transaction_type", "approved_amount", "fee_amount", "net_cash_paid", "disposition"]
TYPES = {"check_cash", "credit_advance"}
DISPOSITIONS = {"approved", "partial", "declined"}
TOL = 0.005


def _parse(output: str) -> dict | None:
    text = output.strip()
    try:
        obj = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return None
    return obj if isinstance(obj, dict) else None


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: The output is empty. Return one JSON object."]
    if "```" in output:
        fixes.append("FIX: Remove the code fences; return the bare JSON object.")
    obj = _parse(output)
    if obj is None:
        return fixes + ["FIX: The output is not a single JSON object."]
    extra = set(obj) - set(REQUIRED)
    missing = [k for k in REQUIRED if k not in obj]
    if missing:
        fixes.append("FIX: A required key is missing; return all six keys.")
    if extra:
        fixes.append("FIX: Remove keys that are not in the output format.")
    if "transaction_type" in obj and obj["transaction_type"] not in TYPES:
        fixes.append("FIX: transaction_type must be the rule name from the record.")
    if "disposition" in obj and obj["disposition"] not in DISPOSITIONS:
        fixes.append("FIX: disposition must follow the disposition rule.")
    for k in ("approved_amount", "fee_amount", "net_cash_paid"):
        if k in obj and not _is_num(obj[k]):
            fixes.append("FIX: Amount fields must be JSON numbers, not strings.")
            break
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = _parse(output)
    if obj is None:
        return ["FAIL: output is not JSON"]
    for k in REQUIRED:
        if k in ("approved_amount", "fee_amount", "net_cash_paid"):
            if not _is_num(obj.get(k)) or abs(obj[k] - exp[k]) > TOL:
                errors.append(f"FAIL: {k} wrong")
        else:
            if type(obj.get(k)) is not type(exp[k]) or obj.get(k) != exp[k]:
                errors.append(f"FAIL: {k} wrong")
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
