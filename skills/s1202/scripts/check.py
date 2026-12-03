#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

GRADES = {"A", "B", "C", "reject"}
TESTS = {"pass", "fail", "not tested"}
CURRENCIES = {"USD", "EUR", "GBP"}
KEYS = ["record_id", "material", "quantity_units", "net_weight_kg", "quality_grade",
        "test_result", "total_value", "value_currency"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output.strip())
    except Exception:
        return None, ["FIX: Output must be a single JSON object with no extra text."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Use exactly the keys: " + ", ".join(KEYS) + ".")
    if obj.get("quality_grade") not in GRADES:
        fixes.append("FIX: quality_grade must be A, B, C or reject.")
    if obj.get("test_result") not in TESTS:
        fixes.append("FIX: test_result must be pass, fail or not tested.")
    if obj.get("value_currency") not in CURRENCIES:
        fixes.append("FIX: value_currency must be USD, EUR or GBP.")
    if not isinstance(obj.get("quantity_units"), int) or isinstance(obj.get("quantity_units"), bool):
        fixes.append("FIX: quantity_units must be an integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, perr = _parse(output)
    if perr or obj is None:
        return errors or perr
    exp = case["expected"]
    for k in KEYS:
        if k not in obj or k not in exp:
            errors.append(f"FAIL: missing key {k}")
            continue
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if ev is not ov:
                errors.append(f"FAIL: {k} mismatch")
        elif isinstance(ev, (int, float)):
            if not isinstance(ov, (int, float)) or isinstance(ov, bool):
                errors.append(f"FAIL: {k} type mismatch")
            elif k == "quantity_units":
                if int(ov) != int(ev) or type(ov) is not int:
                    errors.append(f"FAIL: {k} mismatch")
            else:
                tol = Decimal("0.005")
                if abs(Decimal(str(ov)) - Decimal(str(ev))) > tol:
                    errors.append(f"FAIL: {k} mismatch")
        else:
            if type(ov) is not type(ev) or ov != ev:
                errors.append(f"FAIL: {k} mismatch")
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
