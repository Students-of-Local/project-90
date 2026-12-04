#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VALID_STATUS = {"complete", "incomplete", "inconsistent"}
VALID_MISSING = {"date_of_birth", "guardian_name", "enrollment_date", "service_plan_date", "consent_date", "attendance_entry"}
VALID_INCONS = {"enrollment_vs_service_date", "consent_vs_service_date", "duplicate_entry", "none"}
VALID_ACTION = {"file_as_is", "request_missing_items", "correct_and_refile", "escalate_to_records_office"}


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data = _parse(output)
    if not isinstance(data, dict) or not isinstance(data.get("students"), list):
        return ["FIX: Output must be a JSON object with a \"students\" array."]
    for i, s in enumerate(data["students"]):
        if not isinstance(s, dict):
            fixes.append(f"FIX: students[{i}] must be an object.")
            continue
        if s.get("record_status") not in VALID_STATUS:
            fixes.append(f"FIX: students[{i}].record_status must be one of complete, incomplete, inconsistent.")
        if not isinstance(s.get("missing_fields"), list) or any(x not in VALID_MISSING for x in s.get("missing_fields", [])):
            fixes.append(f"FIX: students[{i}].missing_fields uses an invalid value.")
        if not isinstance(s.get("inconsistent_fields"), list) or any(x not in VALID_INCONS for x in s.get("inconsistent_fields", [])):
            fixes.append(f"FIX: students[{i}].inconsistent_fields uses an invalid value.")
        if s.get("action") not in VALID_ACTION:
            fixes.append(f"FIX: students[{i}].action uses an invalid value.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got = _parse(output)
    exp = case["expected"]
    if type(got) is not dict or set(got.keys()) != {"students"}:
        return ["FAIL: top-level must be an object with only students."]
    if type(got["students"]) is not list or len(got["students"]) != len(exp["students"]):
        return ["FAIL: students array length mismatch."]
    for i, (g, e) in enumerate(zip(got["students"], exp["students"])):
        for k in ("student_id", "record_status", "action"):
            if type(g.get(k)) is not str or g.get(k) != e[k]:
                return [f"FAIL: students[{i}].{k} expected {e[k]!r}."]
        for k in ("missing_fields", "inconsistent_fields"):
            if type(g.get(k)) is not list or sorted(g.get(k)) != sorted(e[k]):
                return [f"FAIL: students[{i}].{k} expected {e[k]!r}."]
    return []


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
