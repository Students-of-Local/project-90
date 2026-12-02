#!/usr/bin/env python3
"""Two-layer checker for s0204."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = ["customer_class", "billable_water_kgal", "service_charge", "capacity_fee", "total_charge"]
CLASSES = {"residential", "commercial", "industrial"}
NUM_KEYS = ["billable_water_kgal", "service_charge", "capacity_fee", "total_charge"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output.strip())
    except Exception:
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    fixes = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must contain exactly the keys: " + ", ".join(KEYS) + ".")
    return obj, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if obj.get("customer_class") not in CLASSES:
        fixes.append("FIX: customer_class must be residential, commercial, or industrial.")
    for k in NUM_KEYS:
        v = obj.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            fixes.append(f"FIX: {k} must be a finite number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if obj["customer_class"] != exp["customer_class"]:
        errors.append("FAIL: customer_class mismatch.")
    for k in NUM_KEYS:
        if not math.isclose(float(obj[k]), float(exp[k]), rel_tol=0, abs_tol=0.005):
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
