#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VALID_METHODS = {"wire", "ach", "check"}
VALID_TYPES = {"freight", "insurance", "other"}


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as e:
        return None, f"FIX: Output is not valid JSON ({e}). Return one JSON object only."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in ("shipment_ref", "payee", "total_payable", "payment_method", "lines"):
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    if obj.get("payment_method") not in VALID_METHODS:
        fixes.append("FIX: payment_method must be wire, ach or check.")
    if not isinstance(obj.get("lines"), list):
        fixes.append("FIX: lines must be an array.")
    else:
        for ln in obj["lines"]:
            if not isinstance(ln, dict) or ln.get("charge_type") not in VALID_TYPES:
                fixes.append("FIX: each line needs charge_type freight, insurance or other.")
                break
    return fixes


def _close(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) < 0.005


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if obj.get("shipment_ref") != exp["shipment_ref"]:
        errors.append("FAIL: shipment_ref differs.")
    if obj.get("payee") != exp["payee"]:
        errors.append("FAIL: payee differs.")
    if not _close(obj.get("total_payable"), exp["total_payable"]):
        errors.append("FAIL: total_payable differs.")
    if obj.get("payment_method") != exp["payment_method"]:
        errors.append("FAIL: payment_method differs.")
    got = obj.get("lines", [])
    want = exp["lines"]
    if len(got) != len(want):
        errors.append("FAIL: line count differs.")
    else:
        for g, w in zip(got, want):
            if g.get("charge_type") != w["charge_type"] or not _close(g.get("amount_due"), w["amount_due"]):
                errors.append("FAIL: a line differs.")
                break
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
