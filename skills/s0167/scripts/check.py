#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["shipment_id", "currency", "total_duty", "total_payment"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    fixes = []
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Unexpected key {k}.")
    return obj, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if not isinstance(obj.get("shipment_id"), str):
        fixes.append("FIX: shipment_id must be a string.")
    if obj.get("currency") != "USD":
        fixes.append("FIX: currency must be USD.")
    for k in ("total_duty", "total_payment"):
        v = obj.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            fixes.append(f"FIX: {k} must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj["shipment_id"]) is not str or obj["shipment_id"] != exp["shipment_id"]:
        errors.append("FAIL: shipment_id mismatch.")
    if obj["currency"] != exp["currency"]:
        errors.append("FAIL: currency mismatch.")
    for k in ("total_duty", "total_payment"):
        if type(obj[k]) not in (int, float) or abs(float(obj[k]) - float(exp[k])) > 0.005:
            errors.append(f"FAIL: {k} mismatch.")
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
