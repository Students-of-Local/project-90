#!/usr/bin/env python3
"""Two-layer checker for the s0699 preschool record-check skill."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["student_id", "iep_status", "consent_status", "service_log_status", "record_complete"]
IEP_VALUES = {"current", "overdue", "missing"}
CONSENT_VALUES = {"on_file", "missing", "expired"}
SERVICE_VALUES = {"complete", "incomplete"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        data = json.loads(output)
    except (ValueError, TypeError):
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be a JSON object."]
    fixes = []
    if set(data.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys student_id, iep_status, consent_status, service_log_status, record_complete.")
    return data, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, fixes = _parse(output)
    if data is None:
        return fixes
    if not isinstance(data.get("student_id"), str):
        fixes.append("FIX: student_id must be a string.")
    if data.get("iep_status") not in IEP_VALUES:
        fixes.append("FIX: iep_status must be current, overdue, or missing.")
    if data.get("consent_status") not in CONSENT_VALUES:
        fixes.append("FIX: consent_status must be on_file, missing, or expired.")
    if data.get("service_log_status") not in SERVICE_VALUES:
        fixes.append("FIX: service_log_status must be complete or incomplete.")
    if not isinstance(data.get("record_complete"), bool):
        fixes.append("FIX: record_complete must be a JSON boolean.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    expected = case["expected"]
    for key in KEYS:
        if key not in expected:
            continue
        want = expected[key]
        got = data[key]
        if type(got) is not type(want) or got != want:
            errors.append(f"FAIL: {key} expected {want!r} got {got!r}.")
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
