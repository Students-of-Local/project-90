#!/usr/bin/env python3
"""Two-layer checker for s0204."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

CLASSES = {"residential", "commercial", "industrial"}
KEYS = ["account_id", "customer_name", "class", "sewer_service_charge", "capacity_fee_total", "total_due"]


def _parse(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown code fences; output only the JSON object."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append(f"FIX: Missing keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove keys not in the format: {', '.join(extra)}.")
    if "class" in obj and obj["class"] not in CLASSES:
        fixes.append("FIX: class must be residential, commercial, or industrial.")
    for k in ("sewer_service_charge", "capacity_fee_total", "total_due"):
        v = obj.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            fixes.append(f"FIX: {k} must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in ("account_id", "customer_name", "class"):
        if type(obj[k]) is not type(exp[k]) or obj[k] != exp[k]:
            errors.append(f"FAIL: {k} mismatch.")
    for k in ("sewer_service_charge", "capacity_fee_total", "total_due"):
        a, b = obj[k], exp[k]
        if isinstance(a, bool) or not isinstance(a, (int, float)):
            errors.append(f"FAIL: {k} type.")
        elif not math.isclose(float(a), float(b), abs_tol=0.005):
            errors.append(f"FAIL: {k} value {a} != {b}.")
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
