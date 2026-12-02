#!/usr/bin/env python3
from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:
        return None, f"FIX: Output is not valid JSON ({e})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    required = ["customer_name", "product_name", "estimated_delivery_date", "delivery_status",
                "warranty_end_date", "warranty_months", "service_contract", "service_contract_end_date"]
    for k in required:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    for k in ("estimated_delivery_date", "warranty_end_date", "service_contract_end_date"):
        if k in obj:
            try:
                _dt.date.fromisoformat(obj[k])
            except Exception:
                fixes.append(f"FIX: {k} must be YYYY-MM-DD.")
    if "warranty_months" in obj and (type(obj["warranty_months"]) is not int):
        fixes.append("FIX: warranty_months must be an integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k, v in exp.items():
        got = obj.get(k)
        if type(got) is not type(v):
            errors.append(f"FAIL: {k} has wrong type.")
        elif isinstance(v, float):
            if abs(got - v) > 1e-9:
                errors.append(f"FAIL: {k} differs.")
        elif got != v:
            errors.append(f"FAIL: {k} differs (expected {v!r}, got {got!r}).")
    extra = set(obj) - set(exp)
    if extra:
        errors.append(f"FAIL: unexpected keys {sorted(extra)}.")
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
