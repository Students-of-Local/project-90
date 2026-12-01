#!/usr/bin/env python3
"""Two-layer checker for s0938."""
from __future__ import annotations

import argparse
import json
import math
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

KEYS = ["reference", "counterparty", "item", "quantity", "unit_price",
        "subtotal", "tax_rate_percent", "tax", "total"]
TEXT = {"reference", "counterparty", "item"}
NUM = {"unit_price", "subtotal", "tax_rate_percent", "tax", "total"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    s = output.strip()
    if not s:
        return None, ["FIX: Output is empty."]
    try:
        obj = json.loads(s)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Keys must be exactly reference, counterparty, item, quantity, unit_price, subtotal, tax_rate_percent, tax, total in that order.")
    for k in TEXT:
        if k in obj and not isinstance(obj[k], str):
            fixes.append(f"FIX: {k} must be a string.")
    if "quantity" in obj and not (isinstance(obj["quantity"], int) and not isinstance(obj["quantity"], bool)):
        fixes.append("FIX: quantity must be an integer.")
    for k in NUM:
        if k in obj and not _is_num(obj[k]):
            fixes.append(f"FIX: {k} must be a bare JSON number.")
    return fixes


def _r2(x: Decimal) -> float:
    return float(x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output.strip())
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if k in TEXT or k == "quantity":
            if type(ov) is not type(ev) or ov != ev:
                errors.append(f"FAIL: {k} expected {ev!r}, got {ov!r}.")
        else:
            if not _is_num(ov) or abs(float(ov) - float(ev)) > 0.005:
                errors.append(f"FAIL: {k} expected {ev}, got {ov}.")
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
