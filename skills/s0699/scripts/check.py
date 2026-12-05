#!/usr/bin/env python3
"""Two-layer checker for the s0699 student-record maintenance skill."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ELEMENTS = {"enrollment_date", "consent_date", "iep_date", "service_minutes", "attendance_days", "guardian_notice_date"}
STATUSES = {"present", "missing", "inconsistent"}
RECORD_STATUSES = {"complete", "incomplete", "inconsistent"}
ACTIONS = {"obtain_consent", "send_guardian_notice", "complete_iep_review", "correct_entry", "record_service_minutes", "none"}


def _is_int(v: Any) -> bool:
    return type(v) is int


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    try:
        obj = json.loads(output)
    except Exception:
        return ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    required = {"student_id", "record_status", "element_checks", "entry_corrections", "follow_up_actions"}
    missing = required - set(obj)
    extra = set(obj) - required
    if missing:
        fixes.append(f"FIX: Missing keys: {sorted(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    if obj.get("record_status") not in RECORD_STATUSES:
        fixes.append("FIX: record_status must be complete, incomplete, or inconsistent.")
    checks = obj.get("element_checks")
    if not isinstance(checks, list):
        fixes.append("FIX: element_checks must be an array.")
    else:
        for c in checks:
            if not isinstance(c, dict) or c.get("element") not in ELEMENTS or c.get("status") not in STATUSES:
                fixes.append("FIX: each element_checks item needs a valid element and status.")
                break
    acts = obj.get("follow_up_actions")
    if not isinstance(acts, list):
        fixes.append("FIX: follow_up_actions must be an array.")
    else:
        for a in acts:
            if not isinstance(a, dict) or a.get("action") not in ACTIONS:
                fixes.append("FIX: each follow_up_actions item must use an allowed action.")
                break
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output)
    if type(obj.get("student_id")) is not str or obj["student_id"] != exp["student_id"]:
        errors.append("FAIL: student_id differs.")
    if type(obj.get("record_status")) is not str or obj["record_status"] != exp["record_status"]:
        errors.append("FAIL: record_status differs.")
    if obj.get("element_checks") != exp["element_checks"]:
        errors.append("FAIL: element_checks differs.")
    if obj.get("entry_corrections") != exp["entry_corrections"]:
        errors.append("FAIL: entry_corrections differs.")
    if obj.get("follow_up_actions") != exp["follow_up_actions"]:
        errors.append("FAIL: follow_up_actions differs.")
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
