from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

VALID_DEFICIENCIES = {
    "design_deficiency",
    "operating_ineffectiveness",
    "documentation_gap",
    "segregation_of_duties",
}
VALID_SEVERITIES = {"low", "medium", "high"}
VALID_WINDOWS = {
    "immediate_30_days",
    "standard_60_days",
    "extended_90_days",
}


def _is_valid_date(d: str) -> bool:
    try:
        dt = datetime.strptime(d, "%Y-%m-%d")
        return dt.strftime("%Y-%m-%d") == d
    except ValueError:
        return False


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    trimmed = output.strip()
    if not trimmed:
        fixes.append("FIX: Output is empty.")
        return fixes

    try:
        data = json.loads(trimmed)
    except Exception as e:
        fixes.append(f"FIX: Output is not valid JSON: {e}")
        return fixes

    if not isinstance(data, dict):
        fixes.append("FIX: Output must be a JSON object.")
        return fixes

    expected_fields = [
        ("audit_id", str),
        ("engagement_name", str),
        ("finding_date", str),
        ("recorded_amount", (int, float)),
        ("audited_amount", (int, float)),
        ("variance_amount", (int, float)),
        ("abs_variance_amount", (int, float)),
        ("control_deficiency_type", str),
        ("severity_classification", str),
        ("remediation_window", str),
    ]

    for field, exp_type in expected_fields:
        if field not in data:
            fixes.append(f"FIX: Missing required field '{field}'.")
        else:
            val = data[field]
            if isinstance(exp_type, tuple):
                if isinstance(val, bool) or not isinstance(val, exp_type) or (isinstance(val, float) and (math.isnan(val) or math.isinf(val))):
                    fixes.append(f"FIX: Field '{field}' must be a finite number.")
            else:
                if not isinstance(val, exp_type) or isinstance(val, bool):
                    fixes.append(f"FIX: Field '{field}' must be a string.")

    extra = set(data.keys()) - {f for f, _ in expected_fields}
    if extra:
        fixes.append(f"FIX: Unexpected extra fields: {sorted(extra)}")

    if "finding_date" in data and isinstance(data["finding_date"], str):
        if not _is_valid_date(data["finding_date"]):
            fixes.append("FIX: 'finding_date' must be in format YYYY-MM-DD.")

    if "control_deficiency_type" in data and data["control_deficiency_type"] not in VALID_DEFICIENCIES:
        fixes.append(f"FIX: 'control_deficiency_type' must be one of {sorted(VALID_DEFICIENCIES)}.")

    if "severity_classification" in data and data["severity_classification"] not in VALID_SEVERITIES:
        fixes.append(f"FIX: 'severity_classification' must be one of {sorted(VALID_SEVERITIES)}.")

    if "remediation_window" in data and data["remediation_window"] not in VALID_WINDOWS:
        fixes.append(f"FIX: 'remediation_window' must be one of {sorted(VALID_WINDOWS)}.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    expected = case.get("expected")
    if expected is None:
        return errors

    data = json.loads(output.strip())

    if set(data.keys()) != set(expected.keys()):
        errors.append(f"FAIL: Keys mismatch. Got {sorted(data.keys())}, expected {sorted(expected.keys())}")
        return errors

    num_tolerance = 1e-4
    for key, exp_val in expected.items():
        act_val = data[key]
        if type(exp_val) is int or type(exp_val) is float:
            if type(act_val) not in (int, float) or isinstance(act_val, bool):
                errors.append(f"FAIL: Field '{key}' expected number, got {type(act_val).__name__}.")
            elif abs(float(act_val) - float(exp_val)) > num_tolerance:
                errors.append(f"FAIL: Field '{key}' expected {exp_val}, got {act_val}.")
        elif isinstance(exp_val, str):
            if not isinstance(act_val, str) or isinstance(act_val, bool):
                errors.append(f"FAIL: Field '{key}' expected string, got {type(act_val).__name__}.")
            elif act_val != exp_val:
                errors.append(f"FAIL: Field '{key}' expected '{exp_val}', got '{act_val}'.")
        else:
            if act_val != exp_val:
                errors.append(f"FAIL: Field '{key}' expected {exp_val}, got {act_val}.")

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
