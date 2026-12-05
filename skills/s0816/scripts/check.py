from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED_ACUITY = {"routine", "urgent", "emergent"}
REQUIRED_KEYS = [
    "record_id",
    "patient_full_name",
    "encounter_date",
    "gestational_age_weeks",
    "fetal_heart_rate_bpm",
    "cervical_dilation_cm",
    "systolic_bp_mmhg",
    "diastolic_bp_mmhg",
    "triage_acuity",
    "transfer_narrative_summary",
]


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    trimmed = output.strip()
    if not trimmed:
        fixes.append("FIX: Output is empty.")
        return fixes

    try:
        data = json.loads(trimmed)
    except Exception as exc:
        fixes.append(f"FIX: Output is not valid JSON: {exc}")
        return fixes

    if not isinstance(data, dict):
        fixes.append("FIX: Output must be a JSON object.")
        return fixes

    for key in REQUIRED_KEYS:
        if key not in data:
            fixes.append(f"FIX: Missing required field '{key}'.")

    for key in data:
        if key not in REQUIRED_KEYS:
            fixes.append(f"FIX: Extra field '{key}' not allowed.")

    if fixes:
        return fixes

    if not isinstance(data["record_id"], str) or not data["record_id"].strip():
        fixes.append("FIX: record_id must be a non-empty string.")
    if not isinstance(data["patient_full_name"], str) or not data["patient_full_name"].strip():
        fixes.append("FIX: patient_full_name must be a non-empty string.")
    if not isinstance(data["encounter_date"], str):
        fixes.append("FIX: encounter_date must be a string formatted YYYY-MM-DD.")
    if isinstance(data["gestational_age_weeks"], bool) or not isinstance(data["gestational_age_weeks"], int):
        fixes.append("FIX: gestational_age_weeks must be an integer.")
    if isinstance(data["fetal_heart_rate_bpm"], bool) or not isinstance(data["fetal_heart_rate_bpm"], int):
        fixes.append("FIX: fetal_heart_rate_bpm must be an integer.")
    if isinstance(data["cervical_dilation_cm"], bool) or not isinstance(data["cervical_dilation_cm"], (int, float)):
        fixes.append("FIX: cervical_dilation_cm must be a number.")
    if isinstance(data["systolic_bp_mmhg"], bool) or not isinstance(data["systolic_bp_mmhg"], int):
        fixes.append("FIX: systolic_bp_mmhg must be an integer.")
    if isinstance(data["diastolic_bp_mmhg"], bool) or not isinstance(data["diastolic_bp_mmhg"], int):
        fixes.append("FIX: diastolic_bp_mmhg must be an integer.")
    if data["triage_acuity"] not in ALLOWED_ACUITY:
        fixes.append(f"FIX: triage_acuity must be one of {sorted(ALLOWED_ACUITY)}.")
    if not isinstance(data["transfer_narrative_summary"], str):
        fixes.append("FIX: transfer_narrative_summary must be a string.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    expected = case.get("expected")
    if not expected or not isinstance(expected, dict):
        return errors

    try:
        actual = json.loads(output.strip())
    except Exception as exc:
        errors.append(f"FAIL: Failed to parse output: {exc}")
        return errors

    for key in REQUIRED_KEYS:
        if key not in actual:
            errors.append(f"FAIL: Missing field {key}")
            continue

        exp_val = expected[key]
        act_val = actual[key]

        # Exact type verification
        if isinstance(exp_val, bool):
            if not isinstance(act_val, bool) or act_val != exp_val:
                errors.append(f"FAIL: Field {key} boolean mismatch")
        elif isinstance(exp_val, int):
            if isinstance(act_val, bool) or not isinstance(act_val, (int, float)) or float(act_val) != float(exp_val):
                errors.append(f"FAIL: Field {key} expected int {exp_val}, got {act_val}")
            elif isinstance(act_val, float) and not act_val.is_integer():
                errors.append(f"FAIL: Field {key} expected whole int {exp_val}, got float {act_val}")
        elif isinstance(exp_val, float):
            if isinstance(act_val, bool) or not isinstance(act_val, (int, float)) or abs(float(act_val) - exp_val) > 1e-4:
                errors.append(f"FAIL: Field {key} expected {exp_val}, got {act_val}")
        elif isinstance(exp_val, str):
            if not isinstance(act_val, str) or act_val != exp_val:
                errors.append(f"FAIL: Field {key} expected {exp_val!r}, got {act_val!r}")
        else:
            if act_val != exp_val:
                errors.append(f"FAIL: Field {key} expected {exp_val!r}, got {act_val!r}")

    # Check no extra keys
    for key in actual:
        if key not in expected:
            errors.append(f"FAIL: Unexpected extra key {key}")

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
