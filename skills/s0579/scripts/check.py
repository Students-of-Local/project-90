#!/usr/bin/env python3
"""Two-layer checker for s0579 (eligibility for financial assistance)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = ["eligible", "monthly_income", "income_limit", "margin"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _shape(obj: dict) -> list[str]:
    fixes: list[str] = []
    if set(obj.keys()) != set(KEYS):
        fixes.append(f"FIX: Output must have exactly the keys {KEYS}.")
    if "eligible" in obj and not isinstance(obj["eligible"], bool):
        fixes.append("FIX: eligible must be a JSON boolean true or false.")
    for k in ("monthly_income", "income_limit", "margin"):
        v = obj.get(k)
        if k in obj and (isinstance(v, bool) or not isinstance(v, (int, float))):
            fixes.append(f"FIX: {k} must be a JSON number.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    fixes.extend(_shape(obj))
    if fixes:
        return fixes
    if not math.isclose(obj["margin"], obj["income_limit"] - obj["monthly_income"], abs_tol=1e-6):
        fixes.append("FIX: margin must equal income_limit minus monthly_income.")
    if obj["eligible"] != (obj["monthly_income"] <= obj["income_limit"]):
        fixes.append("FIX: eligible must be true only when monthly_income is less than or equal to income_limit.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    fixes.extend(_shape(obj))
    if fixes:
        return fixes
    exp = case["expected"]
    if obj["eligible"] is not exp["eligible"]:
        fixes.append("FAIL: eligible differs from expected.")
    for k in ("monthly_income", "income_limit", "margin"):
        tol = 0.0005
        if not math.isclose(float(obj[k]), float(exp[k]), abs_tol=tol):
            fixes.append(f"FAIL: {k} differs from expected.")
    fixes.extend(check_runtime(case["input"], output))
    return fixes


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
