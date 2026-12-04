#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = ["store", "business_date", "cash_sales_total", "card_sales_total", "total_receipts", "expected_cash", "counted_cash", "variance", "balance_status"]
NUM_KEYS = ["cash_sales_total", "card_sales_total", "total_receipts", "expected_cash", "counted_cash", "variance"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    try:
        obj = json.loads(text)
    except Exception:
        return None, ["FIX: Output must be a single JSON object with no prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Unexpected key {k}.")
    for k in NUM_KEYS:
        v = obj.get(k)
        if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))):
            fixes.append(f"FIX: {k} must be a JSON number, not a string.")
    if obj.get("balance_status") not in ("balanced", "over", "short", None):
        fixes.append("FIX: balance_status must be balanced, over, or short.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output.strip())
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if ev != ov or type(ev) is not type(ov):
                errors.append(f"FAIL: {k} mismatch.")
        elif isinstance(ev, (int, float)):
            if not isinstance(ov, (int, float)) or isinstance(ov, bool):
                errors.append(f"FAIL: {k} must be a number.")
            elif not math.isclose(float(ev), float(ov), rel_tol=0, abs_tol=0.005):
                errors.append(f"FAIL: {k} expected {ev}, got {ov}.")
        elif ev != ov:
            errors.append(f"FAIL: {k} expected {ev!r}, got {ov!r}.")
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
