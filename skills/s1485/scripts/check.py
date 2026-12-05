#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"compliant", "non_compliant", "not_addressed"}
ELEMENTS = {"operating_rules", "qualification_guidelines", "training_program", "testing_program", "absent"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except (json.JSONDecodeError, TypeError):
        return None, ["FIX: Output must be a single JSON object."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, fixes = _parse(output)
    if fixes:
        return fixes
    if not isinstance(data, dict):
        return ["FIX: Top-level value must be a JSON object."]
    for key in ("program_name", "findings", "compliant_count", "non_compliant_count"):
        if key not in data:
            fixes.append(f"FIX: Missing key '{key}'.")
    findings = data.get("findings")
    if not isinstance(findings, list):
        fixes.append("FIX: 'findings' must be an array.")
        return fixes
    for i, f in enumerate(findings):
        if not isinstance(f, dict):
            fixes.append(f"FIX: findings[{i}] must be an object.")
            continue
        if f.get("status") not in STATUSES:
            fixes.append(f"FIX: findings[{i}].status must be one of compliant, non_compliant, not_addressed.")
        if f.get("program_element") not in ELEMENTS:
            fixes.append(f"FIX: findings[{i}].program_element is not an allowed value.")
    for k in ("compliant_count", "non_compliant_count"):
        v = data.get(k)
        if type(v) is not int:
            fixes.append(f"FIX: '{k}' must be an integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    exp = case["expected"]
    if data.get("program_name") != exp["program_name"]:
        errors.append("FAIL: program_name mismatch.")
    if type(data.get("compliant_count")) is not int or data["compliant_count"] != exp["compliant_count"]:
        errors.append("FAIL: compliant_count mismatch.")
    if type(data.get("non_compliant_count")) is not int or data["non_compliant_count"] != exp["non_compliant_count"]:
        errors.append("FAIL: non_compliant_count mismatch.")
    if data.get("findings") != exp["findings"]:
        errors.append("FAIL: findings differ from expected.")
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
