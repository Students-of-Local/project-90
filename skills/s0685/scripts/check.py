#!/usr/bin/env python3
"""Two-layer checker for s0685."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"complete_and_accurate", "incomplete", "inaccurate", "incomplete_and_inaccurate"}
MISSING_VALUES = {"enrollment_date", "guardian_contact", "attendance_total", "grade_entry", "policy_signoff", "none"}
INACC_VALUES = {"enrollment_date", "guardian_contact", "attendance_total", "grade_entry", "none"}
KEYS = ["student_id", "record_status", "missing_fields", "inaccurate_fields", "corrections"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys student_id, record_status, missing_fields, inaccurate_fields, corrections.")
    if obj.get("record_status") not in STATUSES:
        fixes.append("FIX: record_status must be one of the allowed enum values.")
    mf = obj.get("missing_fields")
    if not isinstance(mf, list) or not mf or any(v not in MISSING_VALUES for v in mf):
        fixes.append("FIX: missing_fields must be a non-empty list of allowed values.")
    inf = obj.get("inaccurate_fields")
    if not isinstance(inf, list) or not inf or any(v not in INACC_VALUES for v in inf):
        fixes.append("FIX: inaccurate_fields must be a non-empty list of allowed values.")
    c = obj.get("corrections")
    if type(c) is not int or c < 0:
        fixes.append("FIX: corrections must be a non-negative integer.")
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
                errors.append(f"FAIL: {k} differs from expected.")
        elif ev != ov:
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
