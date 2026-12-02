#!/usr/bin/env python3
"""Two-layer checker for s1219."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

CHARGE_TYPES = {"freight", "insurance", "other"}
PAYMENT_METHODS = {"prepaid", "collect", "third_party"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except json.JSONDecodeError as e:
        return None, [f"FIX: Output is not valid JSON ({e.msg})."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data, errs = _parse(output)
    if errs:
        return errs
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    for key in ("shipment_ref", "total_payable", "payment_arrangements"):
        if key not in data:
            fixes.append(f"FIX: Missing key '{key}'.")
    if set(data) - {"shipment_ref", "total_payable", "payment_arrangements"}:
        fixes.append("FIX: Remove keys not in the schema.")
    if not isinstance(data.get("shipment_ref"), str):
        fixes.append("FIX: shipment_ref must be a string.")
    tp = data.get("total_payable")
    if not isinstance(tp, (int, float)) or isinstance(tp, bool) or not math.isfinite(tp):
        fixes.append("FIX: total_payable must be a finite number.")
    arr = data.get("payment_arrangements")
    if not isinstance(arr, list):
        fixes.append("FIX: payment_arrangements must be an array.")
    else:
        for i, item in enumerate(arr):
            if not isinstance(item, dict):
                fixes.append(f"FIX: payment_arrangements[{i}] must be an object.")
                continue
            if item.get("charge_type") not in CHARGE_TYPES:
                fixes.append(f"FIX: payment_arrangements[{i}].charge_type must be freight, insurance or other.")
            if item.get("payment_method") not in PAYMENT_METHODS:
                fixes.append(f"FIX: payment_arrangements[{i}].payment_method must be prepaid, collect or third_party.")
            a = item.get("amount")
            if not isinstance(a, (int, float)) or isinstance(a, bool) or not math.isfinite(a):
                fixes.append(f"FIX: payment_arrangements[{i}].amount must be a finite number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    data = json.loads(output)
    if data.get("shipment_ref") != exp["shipment_ref"]:
        errors.append("FAIL: shipment_ref mismatch.")
    if not math.isclose(float(data["total_payable"]), float(exp["total_payable"]), abs_tol=0.005):
        errors.append("FAIL: total_payable mismatch.")
    got = data["payment_arrangements"]
    want = exp["payment_arrangements"]
    if len(got) != len(want):
        errors.append("FAIL: payment_arrangements length mismatch.")
    else:
        for i, (g, w) in enumerate(zip(got, want)):
            if g.get("charge_type") != w["charge_type"]:
                errors.append(f"FAIL: arrangement {i} charge_type mismatch.")
            if g.get("payment_method") != w["payment_method"]:
                errors.append(f"FAIL: arrangement {i} payment_method mismatch.")
            if not math.isclose(float(g["amount"]), float(w["amount"]), abs_tol=0.005):
                errors.append(f"FAIL: arrangement {i} amount mismatch.")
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
