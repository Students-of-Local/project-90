#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PAYMENT = {"paid", "partially_paid", "unpaid"}
CURRENCY = {"USD", "EUR", "GBP"}


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    try:
        obj = json.loads(output)
    except json.JSONDecodeError:
        return ["FIX: Output must be a single JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    required = ["order_number", "customer_email", "confirmation_date", "payment_status",
                "shipment", "items", "order_total", "currency"]
    for k in required:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    if fixes:
        return fixes
    if not DATE_RE.match(str(obj["confirmation_date"])):
        fixes.append("FIX: confirmation_date must be YYYY-MM-DD.")
    if obj["payment_status"] not in PAYMENT:
        fixes.append("FIX: payment_status must be paid, partially_paid or unpaid.")
    if obj["currency"] not in CURRENCY:
        fixes.append("FIX: currency must be USD, EUR or GBP.")
    if not _is_num(obj["order_total"]):
        fixes.append("FIX: order_total must be a number.")
    if not isinstance(obj["items"], list):
        fixes.append("FIX: items must be an array.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for key in ("order_number", "customer_email", "payment_status", "currency", "confirmation_date"):
        if type(obj[key]) is not type(exp[key]) or obj[key] != exp[key]:
            errors.append(f"FAIL: {key} mismatch.")
    if type(obj["order_total"]) not in (int, float) or abs(obj["order_total"] - exp["order_total"]) > 0.005:
        errors.append("FAIL: order_total mismatch.")
    if obj["shipment"] != exp["shipment"]:
        errors.append("FAIL: shipment mismatch.")
    if len(obj["items"]) != len(exp["items"]):
        errors.append("FAIL: item count mismatch.")
    else:
        for got, want in zip(obj["items"], exp["items"]):
            if got.get("name") != want["name"] or got.get("quantity") != want["quantity"]:
                errors.append("FAIL: item name or quantity mismatch.")
            if not _is_num(got.get("line_total")) or abs(got["line_total"] - want["line_total"]) > 0.005:
                errors.append("FAIL: line_total mismatch.")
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
