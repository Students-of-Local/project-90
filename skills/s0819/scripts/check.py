from __future__ import annotations

import argparse
import calendar
import datetime
import json
import sys
from pathlib import Path
from typing import Any


ALLOWED_INTERVALS = {3, 4, 6}
ALLOWED_STATUSES = {"upcoming", "due", "overdue"}
ALLOWED_ACTIONS = {
    "none",
    "send_reminder",
    "send_sms",
    "phone_call",
    "send_email",
    "send_postcard",
    "escalate_phone_call",
}


def is_valid_date(val: str) -> bool:
    if not isinstance(val, str):
        return False
    try:
        datetime.date.fromisoformat(val)
        return len(val) == 10 and val[4] == "-" and val[7] == "-"
    except ValueError:
        return False


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    raw = output.strip()
    if not raw:
        return ["FIX: Output is empty."]

    # Attempt JSON parse
    try:
        data = json.loads(raw)
    except Exception as e:
        return [f"FIX: Output is not valid JSON: {e}"]

    if not isinstance(data, dict):
        return ["FIX: Root output must be a JSON object."]

    required_top = ["office_id", "as_of_date", "patients", "total_patients", "patients_due_or_overdue", "immediate_contact_count"]
    for key in required_top:
        if key not in data:
            fixes.append(f"FIX: Missing required top-level key '{key}'.")

    if fixes:
        return fixes

    if not isinstance(data["office_id"], str):
        fixes.append("FIX: 'office_id' must be a string.")
    if not is_valid_date(data["as_of_date"]):
        fixes.append("FIX: 'as_of_date' must be a valid YYYY-MM-DD date.")

    if not isinstance(data["patients"], list):
        fixes.append("FIX: 'patients' must be a list.")
    else:
        for idx, pt in enumerate(data["patients"]):
            if not isinstance(pt, dict):
                fixes.append(f"FIX: Patient at index {idx} must be an object.")
                continue
            for field in ["patient_id", "patient_name", "recall_interval_months", "due_date", "recall_status", "contact_action"]:
                if field not in pt:
                    fixes.append(f"FIX: Patient at index {idx} missing '{field}'.")
            if "recall_interval_months" in pt:
                val = pt["recall_interval_months"]
                if not isinstance(val, int) or isinstance(val, bool) or val not in ALLOWED_INTERVALS:
                    fixes.append(f"FIX: Patient at index {idx} 'recall_interval_months' must be 3, 4, or 6.")
            if "due_date" in pt and not is_valid_date(pt["due_date"]):
                fixes.append(f"FIX: Patient at index {idx} 'due_date' must be a valid YYYY-MM-DD date.")
            if "recall_status" in pt and pt["recall_status"] not in ALLOWED_STATUSES:
                fixes.append(f"FIX: Patient at index {idx} 'recall_status' invalid.")
            if "contact_action" in pt and pt["contact_action"] not in ALLOWED_ACTIONS:
                fixes.append(f"FIX: Patient at index {idx} 'contact_action' invalid.")

    for num_key in ["total_patients", "patients_due_or_overdue", "immediate_contact_count"]:
        val = data.get(num_key)
        if not isinstance(val, int) or isinstance(val, bool) or val < 0:
            fixes.append(f"FIX: '{num_key}' must be a non-negative integer.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    expected = case["expected"]
    actual = json.loads(output.strip())

    # Deep comparison
    if actual.keys() != expected.keys():
        return [f"FAIL: Top-level keys do not match expected. Found: {list(actual.keys())}, expected: {list(expected.keys())}"]

    for key in ["office_id", "as_of_date", "total_patients", "patients_due_or_overdue", "immediate_contact_count"]:
        if type(actual[key]) is not type(expected[key]):
            return [f"FAIL: Type mismatch for '{key}': actual {type(actual[key])}, expected {type(expected[key])}"]
        if actual[key] != expected[key]:
            return [f"FAIL: Value mismatch for '{key}': actual {actual[key]}, expected {expected[key]}"]

    exp_patients = expected["patients"]
    act_patients = actual["patients"]
    if len(act_patients) != len(exp_patients):
        return [f"FAIL: Patient list length mismatch: actual {len(act_patients)}, expected {len(exp_patients)}"]

    for idx, (exp_p, act_p) in enumerate(zip(exp_patients, act_patients)):
        if exp_p.keys() != act_p.keys():
            return [f"FAIL: Patient {idx} keys mismatch."]
        for k in exp_p:
            if type(exp_p[k]) is not type(act_p[k]):
                return [f"FAIL: Patient {idx} field '{k}' type mismatch: actual {type(act_p[k])}, expected {type(exp_p[k])}"]
            if act_p[k] != exp_p[k]:
                return [f"FAIL: Patient {idx} field '{k}' mismatch: actual {act_p[k]}, expected {exp_p[k]}"]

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
