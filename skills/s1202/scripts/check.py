#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = ["packet_id", "total_quantity", "total_weight_kg", "failed_lots", "grade_counts", "accepted_value"]
GRADES = ["A", "B", "C", "reject"]


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove code fences; output one bare JSON object."]
    try:
        obj = json.loads(text)
    except Exception:
        return None, ["FIX: Output must be one valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Top-level value must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    if set(obj) - set(KEYS):
        fixes.append("FIX: Remove extra keys.")
    if isinstance(obj.get("total_quantity"), bool) or not isinstance(obj.get("total_quantity"), int):
        fixes.append("FIX: total_quantity must be an integer.")
    if not isinstance(obj.get("failed_lots"), int) or isinstance(obj.get("failed_lots"), bool):
        fixes.append("FIX: failed_lots must be an integer.")
    gc = obj.get("grade_counts")
    if not isinstance(gc, dict) or sorted(gc) != sorted(GRADES):
        fixes.append("FIX: grade_counts must have exactly keys A, B, C, reject.")
    return fixes


def _close(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-6)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        if k == "grade_counts":
            if obj[k] != exp[k]:
                errors.append(f"FAIL: {k} mismatch.")
        elif k in ("packet_id",):
            if not isinstance(obj[k], str) or obj[k] != exp[k]:
                errors.append(f"FAIL: {k} mismatch.")
        elif k in ("total_quantity", "failed_lots"):
            if obj[k] != exp[k]:
                errors.append(f"FAIL: {k} mismatch.")
        else:
            if not _close(obj[k], exp[k]):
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
