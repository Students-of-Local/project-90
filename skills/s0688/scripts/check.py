from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any


def _check_date_format(val: Any) -> bool:
    if not isinstance(val, str):
        return False
    parts = val.split("-")
    if len(parts) != 3 or len(parts[0]) != 4 or len(parts[1]) != 2 or len(parts[2]) != 2:
        return False
    try:
        y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
        if m < 1 or m > 12 or d < 1 or d > 31:
            return False
        return True
    except ValueError:
        return False


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]

    try:
        data = json.loads(output)
    except Exception as e:
        return [f"FIX: Output is not valid JSON: {e}"]

    if not isinstance(data, dict):
        return ["FIX: Top-level output must be a JSON object."]

    required_top = [
        "course_id",
        "term",
        "audit_date",
        "total_enrolled",
        "records",
        "non_compliant_student_count",
        "program_perkins_concentrator_count",
    ]
    for k in required_top:
        if k not in data:
            fixes.append(f"FIX: Missing required property '{k}'.")

    if not _check_date_format(data.get("audit_date")):
        fixes.append("FIX: 'audit_date' must be in YYYY-MM-DD format.")

    records = data.get("records")
    if not isinstance(records, list):
        fixes.append("FIX: 'records' must be a list.")
    else:
        req_record = [
            "student_id",
            "student_name",
            "osha_10_compliant",
            "attendance_rate_pct",
            "attendance_status",
            "perkins_v_concentrator",
            "ferpa_directory_release_allowed",
            "iep_504_accommodations_verified",
            "competency_completion_rate_pct",
            "overall_record_status",
        ]
        for idx, rec in enumerate(records):
            if not isinstance(rec, dict):
                fixes.append(f"FIX: Record at index {idx} must be an object.")
                continue
            for rk in req_record:
                if rk not in rec:
                    fixes.append(f"FIX: Record {idx} missing required field '{rk}'.")
            if rec.get("osha_10_compliant") not in ["compliant", "non_compliant"]:
                fixes.append(f"FIX: Invalid osha_10_compliant at index {idx}.")
            if rec.get("attendance_status") not in ["satisfactory", "chronic_absenteeism_warning", "attendance_contract_required"]:
                fixes.append(f"FIX: Invalid attendance_status at index {idx}.")
            if rec.get("perkins_v_concentrator") not in ["yes", "no"]:
                fixes.append(f"FIX: Invalid perkins_v_concentrator at index {idx}.")
            if rec.get("ferpa_directory_release_allowed") not in ["yes", "no"]:
                fixes.append(f"FIX: Invalid ferpa_directory_release_allowed at index {idx}.")
            if rec.get("iep_504_accommodations_verified") not in ["yes", "no"]:
                fixes.append(f"FIX: Invalid iep_504_accommodations_verified at index {idx}.")
            if rec.get("overall_record_status") not in ["complete_and_compliant", "action_required"]:
                fixes.append(f"FIX: Invalid overall_record_status at index {idx}.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input", {}), output)
    if errors:
        return [f"FAIL: {e}" for e in errors]

    expected = case.get("expected")
    if expected is None:
        return []

    try:
        actual = json.loads(output)
    except Exception as e:
        return [f"FAIL: Unable to re-parse output during grading: {e}"]

    def approx_eq(a: Any, b: Any, tol: float = 0.05) -> bool:
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            if isinstance(a, bool) or isinstance(b, bool):
                return a is b
            return math.isclose(float(a), float(b), abs_tol=tol)
        return False

    # Exact checks on top level
    if actual.get("course_id") != expected.get("course_id"):
        return [f"FAIL: course_id mismatch: expected {expected.get('course_id')}, got {actual.get('course_id')}"]
    if actual.get("term") != expected.get("term"):
        return [f"FAIL: term mismatch: expected {expected.get('term')}, got {actual.get('term')}"]
    if actual.get("audit_date") != expected.get("audit_date"):
        return [f"FAIL: audit_date mismatch: expected {expected.get('audit_date')}, got {actual.get('audit_date')}"]

    for int_key in ["total_enrolled", "non_compliant_student_count", "program_perkins_concentrator_count"]:
        val_act = actual.get(int_key)
        val_exp = expected.get(int_key)
        if not isinstance(val_act, int) or isinstance(val_act, bool):
            return [f"FAIL: {int_key} must be an integer, got {type(val_act).__name__}"]
        if val_act != val_exp:
            return [f"FAIL: {int_key} mismatch: expected {val_exp}, got {val_act}"]

    act_records = actual.get("records", [])
    exp_records = expected.get("records", [])
    if len(act_records) != len(exp_records):
        return [f"FAIL: records count mismatch: expected {len(exp_records)}, got {len(act_records)}"]

    for idx, (ar, er) in enumerate(zip(act_records, exp_records)):
        for str_key in [
            "student_id",
            "student_name",
            "osha_10_compliant",
            "attendance_status",
            "perkins_v_concentrator",
            "ferpa_directory_release_allowed",
            "iep_504_accommodations_verified",
            "overall_record_status",
        ]:
            if ar.get(str_key) != er.get(str_key):
                return [f"FAIL: Record {idx} '{str_key}' mismatch: expected '{er.get(str_key)}', got '{ar.get(str_key)}'"]

        for num_key in ["attendance_rate_pct", "competency_completion_rate_pct"]:
            act_num = ar.get(num_key)
            exp_num = er.get(num_key)
            if not isinstance(act_num, (int, float)) or isinstance(act_num, bool):
                return [f"FAIL: Record {idx} '{num_key}' must be numeric"]
            if not approx_eq(act_num, exp_num, 0.05):
                return [f"FAIL: Record {idx} '{num_key}' mismatch: expected {exp_num}, got {act_num}"]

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
