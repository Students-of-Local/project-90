from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

ALLOWED_DECISIONS = {"APPROVED", "REVISE_AND_RESUBMIT", "REJECTED"}


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    trimmed = output.strip()
    if not trimmed:
        return ["FIX: Output is empty."]

    try:
        data = json.loads(trimmed)
    except Exception as exc:
        return [f"FIX: Output must be valid JSON: {exc}"]

    if not isinstance(data, dict):
        return ["FIX: Root JSON value must be an object."]

    required_keys = [
        "project_id",
        "deliverable_id",
        "test_pass_rate_pct",
        "critical_defects_count",
        "meets_quality_standards",
        "submission_decision",
    ]
    for k in required_keys:
        if k not in data:
            fixes.append(f"FIX: Missing required field '{k}'.")

    extra_keys = set(data.keys()) - set(required_keys)
    if extra_keys:
        fixes.append(f"FIX: Unexpected fields: {sorted(extra_keys)}")

    if fixes:
        return fixes

    if not isinstance(data["project_id"], str) or not data["project_id"].strip():
        fixes.append("FIX: 'project_id' must be a non-empty string.")
    if not isinstance(data["deliverable_id"], str) or not data["deliverable_id"].strip():
        fixes.append("FIX: 'deliverable_id' must be a non-empty string.")

    if isinstance(data["test_pass_rate_pct"], bool) or not isinstance(data["test_pass_rate_pct"], (int, float)):
        fixes.append("FIX: 'test_pass_rate_pct' must be a number.")

    if isinstance(data["critical_defects_count"], bool) or not isinstance(data["critical_defects_count"], int):
        fixes.append("FIX: 'critical_defects_count' must be an integer.")

    if not isinstance(data["meets_quality_standards"], bool):
        fixes.append("FIX: 'meets_quality_standards' must be a boolean.")

    if not isinstance(data["submission_decision"], str) or data["submission_decision"] not in ALLOWED_DECISIONS:
        fixes.append(f"FIX: 'submission_decision' must be one of {sorted(ALLOWED_DECISIONS)}.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    data = json.loads(output.strip())
    expected = case.get("expected")
    if expected is None:
        return ["FAIL: case is missing 'expected' answer."]

    # Strict type and equality checks
    for field in ["project_id", "deliverable_id", "submission_decision"]:
        if not isinstance(data[field], str):
            errors.append(f"FAIL: Field '{field}' expected string, got {type(data[field]).__name__}.")
        elif data[field] != expected[field]:
            errors.append(f"FAIL: Field '{field}' mismatch: expected '{expected[field]}', got '{data[field]}'.")

    if not isinstance(data["meets_quality_standards"], bool):
        errors.append("FAIL: Field 'meets_quality_standards' expected boolean.")
    elif data["meets_quality_standards"] is not expected["meets_quality_standards"]:
        errors.append(
            f"FAIL: Field 'meets_quality_standards' mismatch: expected {expected['meets_quality_standards']}, got {data['meets_quality_standards']}."
        )

    if isinstance(data["critical_defects_count"], bool) or not isinstance(data["critical_defects_count"], int):
        errors.append("FAIL: Field 'critical_defects_count' expected integer.")
    elif data["critical_defects_count"] != expected["critical_defects_count"]:
        errors.append(
            f"FAIL: Field 'critical_defects_count' mismatch: expected {expected['critical_defects_count']}, got {data['critical_defects_count']}."
        )

    if isinstance(data["test_pass_rate_pct"], bool) or not isinstance(data["test_pass_rate_pct"], (int, float)):
        errors.append("FAIL: Field 'test_pass_rate_pct' expected number.")
    else:
        exp_rate = float(expected["test_pass_rate_pct"])
        act_rate = float(data["test_pass_rate_pct"])
        if math.isnan(act_rate) or abs(act_rate - exp_rate) > 1e-4:
            errors.append(f"FAIL: Field 'test_pass_rate_pct' mismatch: expected {exp_rate}, got {act_rate}.")

    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = check_runtime(case.get("input"), output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
