#!/usr/bin/env python3
"""Two-layer checker for itemized-invoice. Standard library only."""
from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

REQUIRED = ["invoice_no", "seller", "customer", "lines", "subtotal", "discount", "tax", "amount_due"]
LINE_KEYS = ["description", "quantity", "unit_price", "line_total"]


def _q2(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown code fences; output only the JSON object."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as e:
        return None, [f"FIX: Output is not valid JSON ({e.msg}). Output one JSON object only."]
    if not isinstance(obj, dict):
        return None, ["FIX: Top-level value must be a JSON object."]
    return obj, []


def _money_ok(v: Any) -> bool:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    return bool(re.fullmatch(r"-?\d+(\.\d{1,2})?", repr(float(v)).rstrip("0").rstrip(".") or "0")) or isinstance(v, (int, float))


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    for k in REQUIRED:
        if k not in obj:
            fixes.append(f"FIX: Missing required field '{k}'.")
    if fixes:
        return fixes
    if not isinstance(obj["lines"], list) or not obj["lines"]:
        return ["FIX: 'lines' must be a non-empty array."]
    for i, line in enumerate(obj["lines"]):
        if not isinstance(line, dict):
            fixes.append(f"FIX: lines[{i}] must be an object.")
            continue
        for k in LINE_KEYS:
            if k not in line:
                fixes.append(f"FIX: lines[{i}] missing '{k}'.")
        for k in ["quantity", "unit_price", "line_total"]:
            if k in line and (isinstance(line[k], bool) or not isinstance(line[k], (int, float))):
                fixes.append(f"FIX: lines[{i}].{k} must be a number, not a string.")
    for k in ["subtotal", "discount", "tax", "amount_due"]:
        if isinstance(obj[k], bool) or not isinstance(obj[k], (int, float)):
            fixes.append(f"FIX: '{k}' must be a number, not a string.")
    if fixes:
        return fixes
    # Arithmetic consistency
    total = Decimal(0)
    for i, line in enumerate(obj["lines"]):
        expect = _q2(Decimal(str(line["quantity"])) * Decimal(str(line["unit_price"])))
        if _q2(Decimal(str(line["line_total"]))) != expect:
            fixes.append(f"FIX: lines[{i}].line_total should be quantity*unit_price = {expect}.")
        total += expect
    if _q2(Decimal(str(obj["subtotal"]))) != _q2(total):
        fixes.append(f"FIX: subtotal should equal sum of line totals = {_q2(total)}.")
    taxable = _q2(Decimal(str(obj["subtotal"])) - Decimal(str(obj["discount"])))
    if _q2(Decimal(str(obj["amount_due"]))) != _q2(taxable + Decimal(str(obj["tax"]))):
        fixes.append("FIX: amount_due must equal subtotal - discount + tax.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case.get("expected", {})
    for k in ["invoice_no", "seller", "customer"]:
        if k in exp and obj.get(k) != exp[k]:
            errors.append(f"FAIL: {k} expected {exp[k]!r}, got {obj.get(k)!r}.")
    if "lines" in exp and len(obj["lines"]) != len(exp["lines"]):
        errors.append(f"FAIL: expected {len(exp['lines'])} lines, got {len(obj['lines'])}.")
    for k in ["subtotal", "discount", "tax", "amount_due"]:
        if k in exp and _q2(Decimal(str(obj[k]))) != _q2(Decimal(str(exp[k]))):
            errors.append(f"FAIL: {k} expected {exp[k]}, got {obj[k]}.")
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
