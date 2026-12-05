#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"complete_and_accurate", "incomplete", "inconsistent", "incomplete_and_inconsistent"}
MISSING_NAMES = {"iep_date", "parent_signature", "evaluation_report", "service_log", "progress_note", "consent_form"}
INCONSISTENT_NAMES = {"date_mismatch", "service_minutes_mismatch", "name_mismatch", "missing_entry_for_period"}
KEYS = ["student_id", "record_status", "missing_items", "inconsistent_items", "total_service_minutes_logged", "total_service_minutes_required"]


def _parse(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output must be a single JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must contain exactly the six required keys.")
    if obj.get("record_status") not in STATUSES:
        fixes.append("FIX: record_status must be one of the four allowed values.")
    for k in ("missing_items", "inconsistent_items"):
        if not isinstance(obj.get(k), list):
            fixes.append(f"FIX: {k} must be a list.")
    if isinstance(obj.get("missing_items"), list) and any(x not in MISSING_NAMES for x in obj["missing_items"]):
        fixes.append("FIX: missing_items contains an unknown item name.")
    if isinstance(obj.get("inconsistent_items"), list) and any(x not in INCONSISTENT_NAMES for x in obj["inconsistent_items"]):
        fixes.append("FIX: inconsistent_items contains an unknown item name.")
    for k in ("total_service_minutes_logged", "total_service_minutes_required"):
        v = obj.get(k)
        if type(v) is not int or v < 0:
            fixes.append(f"FIX: {k} must be a non-negative integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: {k} has wrong JSON type.")
        elif obj[k] != exp[k]:
            errors.append(f"FAIL: {k} does not match expected value.")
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
