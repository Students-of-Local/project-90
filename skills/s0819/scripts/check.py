from __future__ import annotations

import argparse
import calendar
import datetime
import json
import sys
from pathlib import Path
from typing import Any

VALID_INTERVALS = {3, 4, 6, 12}
VALID_STATUSES = {"overdue", "due_soon", "scheduled"}
VALID_ACTIONS = {
    "call_patient",
    "send_overdue_email",
    "send_overdue_postcard",
    "call_to_schedule",
    "send_email_reminder",
    "send_postcard_reminder",
    "none",
}


def _is_valid_iso_date(s: Any) -> bool:
    if not isinstance(s, str) or len(s) != 10:
        return False
    try:
        datetime.date.fromisoformat(s)
        return True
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
    except Exception:
        fixes.append("FIX: Output is not valid JSON.")
        return fixes

    if not isinstance(data, dict):
        fixes.append("FIX: Output must be a JSON object.")
        return fixes

    required_top = ["clinic_name", "as_of_date", "total_patients_reviewed", "scheduled_recalls", "overdue_count", "patients"]
    for key in required_top:
        if key not in data:
            fixes.append(f"FIX: Missing top-level key: {key}.")

    if fixes:
        return fixes

    if not isinstance(data["clinic_name"], str):
        fixes.append("FIX: clinic_name must be a string.")
    if not _is_valid_iso_date(data["as_of_date"]):
        fixes.append("FIX: as_of_date must be a valid YYYY-MM-DD date string.")
    if not isinstance(data["total_patients_reviewed"], int) or isinstance(data["total_patients_reviewed"], bool):
        fixes.append("FIX: total_patients_reviewed must be an integer.")
    if not isinstance(data["scheduled_recalls"], int) or isinstance(data["scheduled_recalls"], bool):
        fixes.append("FIX: scheduled_recalls must be an integer.")
    if not isinstance(data["overdue_count"], int) or isinstance(data["overdue_count"], bool):
        fixes.append("FIX: overdue_count must be an integer.")

    if not isinstance(data["patients"], list):
        fixes.append("FIX: patients must be a list.")
        return fixes

    patient_keys = ["patient_id", "patient_name", "recall_interval_months", "recall_due_date", "status", "action"]
    for idx, p in enumerate(data["patients"]):
        if not isinstance(p, dict):
            fixes.append(f"FIX: Patient entry at index {idx} must be an object.")
            continue
        for pk in patient_keys:
            if pk not in p:
                fixes.append(f"FIX: Patient entry at index {idx} missing key: {pk}.")
        if "patient_id" in p and not isinstance(p["patient_id"], str):
            fixes.append(f"FIX: patient_id at index {idx} must be a string.")
        if "patient_name" in p and not isinstance(p["patient_name"], str):
            fixes.append(f"FIX: patient_name at index {idx} must be a string.")
        if "recall_interval_months" in p:
            val = p["recall_interval_months"]
            if not isinstance(val, int) or isinstance(val, bool) or val not in VALID_INTERVALS:
                fixes.append(f"FIX: recall_interval_months at index {idx} must be 3, 4, 6, or 12.")
        if "recall_due_date" in p and not _is_valid_iso_date(p["recall_due_date"]):
            fixes.append(f"FIX: recall_due_date at index {idx} must be a valid YYYY-MM-DD date string.")
        if "status" in p and p["status"] not in VALID_STATUSES:
            fixes.append(f"FIX: status at index {idx} must be 'overdue', 'due_soon', or 'scheduled'.")
        if "action" in p and p["action"] not in VALID_ACTIONS:
            fixes.append(f"FIX: action at index {idx} is invalid.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input", {}), output)
    if errors:
        return errors

    expected = case.get("expected")
    if expected is None:
        return errors

    data = json.loads(output.strip())

    # Exact top-level checks
    for field in ["clinic_name", "as_of_date", "total_patients_reviewed", "scheduled_recalls", "overdue_count"]:
        exp_val = expected.get(field)
        got_val = data.get(field)
        if type(exp_val) is not type(got_val) or exp_val != got_val:
            errors.append(f"FAIL: Field {field} mismatch: expected {exp_val!r}, got {got_val!r}.")

    exp_patients = expected.get("patients", [])
    got_patients = data.get("patients", [])
    if len(exp_patients) != len(got_patients):
        errors.append(f"FAIL: patients count mismatch: expected {len(exp_patients)}, got {len(got_patients)}.")
        return errors

    for i, (exp_p, got_p) in enumerate(zip(exp_patients, got_patients)):
        for k in ["patient_id", "patient_name", "recall_interval_months", "recall_due_date", "status", "action"]:
            exp_v = exp_p.get(k)
            got_v = got_p.get(k)
            if type(exp_v) is not type(got_v) or exp_v != got_v:
                errors.append(f"FAIL: Patient [{i}][{k}] mismatch: expected {exp_v!r}, got {got_v!r}.")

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
