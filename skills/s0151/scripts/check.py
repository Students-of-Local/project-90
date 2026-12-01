#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = ["merchant", "gross_sales", "refunds", "net_revenue", "total_expenses"]
NUM_KEYS = ["gross_sales", "refunds", "net_revenue", "total_expenses"]


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys merchant, gross_sales, refunds, net_revenue, total_expenses.")
    if not isinstance(obj.get("merchant"), str):
        fixes.append("FIX: merchant must be a string.")
    for k in NUM_KEYS:
        v = obj.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            fixes.append(f"FIX: {k} must be a finite JSON number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if not isinstance(obj["merchant"], str) or obj["merchant"] != exp["merchant"]:
        errors.append("FAIL: merchant mismatch.")
    for k in NUM_KEYS:
        v = obj[k]
        e = exp[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            errors.append(f"FAIL: {k} wrong type.")
        elif abs(float(v) - float(e)) > 0.001:
            errors.append(f"FAIL: {k} expected {e}, got {v}.")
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
