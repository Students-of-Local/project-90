#!/usr/bin/env python3
"""Two-layer checker for s1351."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DAYS = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday"}
SERVICES = {"repair", "maintenance", "installation"}
KEYS = ["customer_name", "service_type", "scheduled_day", "scheduled_hour",
        "work_order_status", "house_requisition_count", "stock_order_count"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output one JSON object."]
    try:
        obj = json.loads(text)
    except Exception:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _type_ok(v: Any, kind: str) -> bool:
    if kind == "int":
        return isinstance(v, int) and not isinstance(v, bool)
    return isinstance(v, str)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Use exactly the seven required keys.")
        return fixes
    if obj["service_type"] not in SERVICES:
        fixes.append("FIX: service_type must be repair, maintenance, or installation.")
    if obj["scheduled_day"] not in DAYS:
        fixes.append("FIX: scheduled_day must be a lowercase weekday.")
    if not _type_ok(obj["scheduled_hour"], "int") or not (8 <= obj["scheduled_hour"] <= 17):
        fixes.append("FIX: scheduled_hour must be an integer from 8 to 17.")
    if obj["work_order_status"] != "opened":
        fixes.append("FIX: work_order_status must be \"opened\".")
    for k in ("house_requisition_count", "stock_order_count"):
        if not _type_ok(obj[k], "int") or obj[k] < 0:
            fixes.append(f"FIX: {k} must be a non-negative integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} has wrong type.")
        elif isinstance(ev, float):
            if abs(ev - ov) > 1e-9:
                errors.append(f"FAIL: {k} differs.")
        elif ev != ov:
            errors.append(f"FAIL: {k} differs.")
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
