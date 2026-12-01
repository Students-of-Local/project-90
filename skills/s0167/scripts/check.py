#!/usr/bin/env python3
"""Two-layer checker for s0167 (duty and tariff calculation)."""
from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

REQUIRED = ["duty_amount", "fee_amount", "total_owed", "currency"]
MONEY = ["duty_amount", "fee_amount", "total_owed"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove the markdown code fence; output raw JSON only."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _schema_fixes(obj: dict) -> list[str]:
    fixes: list[str] = []
    for key in REQUIRED:
        if key not in obj:
            fixes.append(f"FIX: Missing required field '{key}'.")
    extra = set(obj) - set(REQUIRED)
    if extra:
        fixes.append(f"FIX: Remove extra fields: {sorted(extra)}.")
    for key in MONEY:
        if key in obj and (type(obj[key]) not in (int, float)):
            fixes.append(f"FIX: '{key}' must be a JSON number, not {type(obj[key]).__name__}.")
    if "currency" in obj and type(obj["currency"]) is not str:
        fixes.append("FIX: 'currency' must be a JSON string.")
    return fixes


def _arith_fixes(obj: dict) -> list[str]:
    fixes: list[str] = []
    try:
        d = Decimal(str(obj["duty_amount"]))
        f = Decimal(str(obj["fee_amount"]))
        t = Decimal(str(obj["total_owed"]))
    except (KeyError, ArithmeticError, ValueError):
        return fixes
    if (d + f).quantize(Decimal("0.01"), ROUND_HALF_UP) != t.quantize(Decimal("0.01"), ROUND_HALF_UP):
        fixes.append("FIX: total_owed must equal duty_amount + fee_amount.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    fixes.extend(_schema_fixes(obj))
    if not fixes:
        fixes.extend(_arith_fixes(obj))
    return fixes


def _same_money(a: Any, b: Any) -> bool:
    if type(a) not in (int, float) or type(b) not in (int, float):
        return False
    tol = Decimal("0.005")
    return abs(Decimal(str(a)) - Decimal(str(b))) < tol


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for key in MONEY:
        if not _same_money(obj[key], exp[key]):
            errors.append(f"FAIL: {key} expected {exp[key]} got {obj[key]}.")
    if type(obj["currency"]) is not str or obj["currency"] != exp["currency"]:
        errors.append(f"FAIL: currency expected {exp['currency']!r} got {obj['currency']!r}.")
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
