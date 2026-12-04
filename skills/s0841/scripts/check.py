#!/usr/bin/env python3
"""Deterministic two-layer checker for the medical records compilation skill."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VISIT_TYPES = {"office_visit", "telehealth", "inpatient", "emergency"}
STATUSES = {"active", "resolved", "chronic"}
KEYS = ["record_number", "patient_name", "visit_date", "visit_type", "diagnoses", "treatments"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except json.JSONDecodeError as exc:
        return None, f"FIX: Output is not valid JSON ({exc.msg})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    for key in KEYS:
        if key not in data:
            fixes.append(f"FIX: Missing required key '{key}'.")
    extra = set(data) - set(KEYS)
    for key in sorted(extra):
        fixes.append(f"FIX: Remove unexpected key '{key}'.")
    if isinstance(data.get("visit_date"), str) and not DATE_RE.match(data["visit_date"]):
        fixes.append("FIX: visit_date must be YYYY-MM-DD.")
    if data.get("visit_type") not in VISIT_TYPES:
        fixes.append("FIX: visit_type must be one of office_visit, telehealth, inpatient, emergency.")
    for d in data.get("diagnoses", []) or []:
        if not isinstance(d, dict) or d.get("status") not in STATUSES:
            fixes.append("FIX: each diagnosis status must be active, resolved, or chronic.")
    for t in data.get("treatments", []) or []:
        if not isinstance(t, dict) or type(t.get("quantity")) is not int:
            fixes.append("FIX: treatment quantity must be an integer, not a string or float.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    exp = case["expected"]
    for key in KEYS:
        if type(data[key]) is not type(exp[key]):
            errors.append(f"FAIL: '{key}' has wrong JSON type.")
        elif data[key] != exp[key]:
            errors.append(f"FAIL: '{key}' differs from expected.")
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
