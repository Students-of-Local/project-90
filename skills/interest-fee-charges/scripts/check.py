#!/usr/bin/env python3
"""Two-layer checker for interest-fee-charges."""
from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

KEYS = ["interest_charge", "fees", "service_charge", "discount", "principal", "equity", "balance_due"]
AMOUNT_RE = re.compile(r"^-?\d+\.\d{2}$")


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output only the JSON object."]
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level value must be a JSON object."]
    return data, []


def _schema_fixes(data: dict) -> list[str]:
    fixes = []
    missing = [k for k in KEYS if k not in data]
    extra = [k for k in data if k not in KEYS]
    if missing:
        fixes.append(f"FIX: Missing keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove extra keys: {', '.join(extra)}.")
    for k in KEYS:
        if k in data and (not isinstance(data[k], str) or not AMOUNT_RE.match(data[k])):
            fixes.append(f"FIX: '{k}' must be a string with exactly two decimals, e.g. \"0.00\".")
    return fixes


def _d(v: str) -> Decimal:
    return Decimal(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, fixes = _parse(output)
    if data is None:
        return fixes
    fixes.extend(_schema_fixes(data))
    if fixes:
        return fixes
    if _d(data["balance_due"]) != (_d(data["principal"]) + _d(data["interest_charge"]) + _d(data["fees"])
                                  + _d(data["service_charge"]) - _d(data["discount"]) - _d(data["equity"])).quantize(Decimal("0.01")):
        fixes.append("FIX: balance_due must equal principal + interest_charge + fees + service_charge - discount - equity.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case.get("expected")
    if not isinstance(exp, dict):
        return errors
    data, _ = _parse(output)
    for k in KEYS:
        if k in exp and data.get(k) != exp[k]:
            errors.append(f"FAIL: {k} expected {exp[k]} got {data.get(k)}.")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(open(args.case, encoding="utf-8").read())
    output = open(args.output, encoding="utf-8").read()
    issues = check_runtime(case["input"], output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
