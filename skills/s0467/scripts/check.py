#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return None, ["FIX: Output must be a single JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    required = ["drawing_id", "verdict", "estimate_total", "discrepancy_count", "discrepancies"]
    for key in required:
        if key not in obj:
            fixes.append(f"FIX: Missing key '{key}'.")
    if set(obj) - set(required):
        fixes.append("FIX: Remove keys that are not in the output format.")
    if obj.get("verdict") not in ("accurate", "discrepancies_found"):
        fixes.append("FIX: verdict must be 'accurate' or 'discrepancies_found'.")
    discs = obj.get("discrepancies")
    if isinstance(discs, list):
        if obj.get("discrepancy_count") != len(discs):
            fixes.append("FIX: discrepancy_count must equal the length of discrepancies.")
        expect = "accurate" if not discs else "discrepancies_found"
        if obj.get("verdict") != expect:
            fixes.append("FIX: verdict does not match the discrepancy list.")
    return fixes


def _same_number(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    tol = max(abs(b), 1.0) * 1e-9
    return abs(a - b) <= tol


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, _ = _parse(output)
    if obj is None:
        return errors
    exp = case["expected"]
    if type(obj.get("drawing_id")) is not str or obj.get("drawing_id") != exp["drawing_id"]:
        errors.append("FAIL: drawing_id differs from expected.")
    if not _same_number(obj.get("estimate_total"), exp["estimate_total"]):
        errors.append("FAIL: estimate_total differs from expected.")
    if type(obj.get("discrepancy_count")) is not int or obj.get("discrepancy_count") != exp["discrepancy_count"]:
        errors.append("FAIL: discrepancy_count differs from expected.")
    if obj.get("verdict") != exp["verdict"]:
        errors.append("FAIL: verdict differs from expected.")
    if obj.get("discrepancies") != exp["discrepancies"]:
        errors.append("FAIL: discrepancies differ from expected.")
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
