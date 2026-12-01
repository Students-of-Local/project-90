#!/usr/bin/env python3
"""Deterministic two-layer checker for s0059."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

MEASURES = {"water_use", "demand", "quality"}
STATUSES = {"within_threshold", "above_threshold", "below_threshold"}
KEYS = ["area", "measure", "reading", "status", "report_date"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output raw JSON only."]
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
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Object must have exactly the keys area, measure, reading, status, report_date.")
        return fixes
    if not isinstance(obj["area"], str):
        fixes.append("FIX: area must be a string.")
    if obj["measure"] not in MEASURES:
        fixes.append("FIX: measure must be one of water_use, demand, quality.")
    if isinstance(obj["reading"], bool) or not isinstance(obj["reading"], (int, float)):
        fixes.append("FIX: reading must be a JSON number.")
    if obj["status"] not in STATUSES:
        fixes.append("FIX: status must be within_threshold, above_threshold, or below_threshold.")
    if not isinstance(obj["report_date"], str) or len(obj["report_date"]) != 10 or obj["report_date"][4] != "-" or obj["report_date"][7] != "-":
        fixes.append("FIX: report_date must be YYYY-MM-DD.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: {k} has wrong JSON type.")
            continue
        if isinstance(exp[k], float):
            tol = 0.0005
            if abs(obj[k] - exp[k]) > tol:
                errors.append(f"FAIL: {k} differs from expected.")
        elif obj[k] != exp[k]:
            errors.append(f"FAIL: {k} differs from expected.")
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
