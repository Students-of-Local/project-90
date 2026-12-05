from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

DATE_REGEX = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _validate_types_and_schema(data: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ["FIX: Root output must be a JSON object."]

    top_keys = [
        "facility_name",
        "work_order_no",
        "service_date",
        "work_order_record",
        "test_report_record",
        "maintenance_report_record",
        "record_reconciliation",
    ]
    for k in top_keys:
        if k not in data:
            fixes.append(f"FIX: Missing required top-level property '{k}'.")

    if fixes:
        return fixes

    if not isinstance(data["facility_name"], str):
        fixes.append("FIX: 'facility_name' must be a string.")
    if not isinstance(data["work_order_no"], str):
        fixes.append("FIX: 'work_order_no' must be a string.")
    if not isinstance(data["service_date"], str) or not DATE_REGEX.match(data["service_date"]):
        fixes.append("FIX: 'service_date' must be in YYYY-MM-DD format.")

    wor = data["work_order_record"]
    if not isinstance(wor, dict):
        fixes.append("FIX: 'work_order_record' must be an object.")
    else:
        for k in ["service_type", "client_department", "reported_issue", "labor_hours", "materials_cost", "billing_status"]:
            if k not in wor:
                fixes.append(f"FIX: 'work_order_record' missing property '{k}'.")
        if "service_type" in wor and wor["service_type"] not in {"installation", "preventive_maintenance", "corrective_repair", "emergency_service"}:
            fixes.append("FIX: Invalid 'service_type'.")
        if "billing_status" in wor and wor["billing_status"] not in {"billable", "warranty", "maintenance_contract", "non_billable"}:
            fixes.append("FIX: Invalid 'billing_status'.")

    trr = data["test_report_record"]
    if not isinstance(trr, dict):
        fixes.append("FIX: 'test_report_record' must be an object.")
    else:
        for k in ["report_id", "audio_snr_db", "video_jitter_ms", "hdmi_edid_handshake", "acoustic_spl_db", "test_verdict"]:
            if k not in trr:
                fixes.append(f"FIX: 'test_report_record' missing property '{k}'.")
        if "hdmi_edid_handshake" in trr and trr["hdmi_edid_handshake"] not in {"pass", "fail"}:
            fixes.append("FIX: Invalid 'hdmi_edid_handshake'.")
        if "test_verdict" in trr and trr["test_verdict"] not in {"pass", "conditional_pass", "fail"}:
            fixes.append("FIX: Invalid 'test_verdict'.")

    mrr = data["maintenance_report_record"]
    if not isinstance(mrr, dict):
        fixes.append("FIX: 'maintenance_report_record' must be an object.")
    else:
        for k in ["maintenance_id", "primary_system", "action_taken", "parts_replaced_count", "equipment_operational_status"]:
            if k not in mrr:
                fixes.append(f"FIX: 'maintenance_report_record' missing property '{k}'.")
        if "primary_system" in mrr and mrr["primary_system"] not in {"conference_room_display", "auditorium_pa", "video_wall", "telepresence_suite", "paging_intercom"}:
            fixes.append("FIX: Invalid 'primary_system'.")
        if "action_taken" in mrr and mrr["action_taken"] not in {"firmware_upgrade", "cable_replacement", "filter_cleaning", "amplifier_recalibration", "component_swap"}:
            fixes.append("FIX: Invalid 'action_taken'.")
        if "equipment_operational_status" in mrr and mrr["equipment_operational_status"] not in {"fully_operational", "operational_with_limitations", "offline_pending_parts"}:
            fixes.append("FIX: Invalid 'equipment_operational_status'.")

    rec = data["record_reconciliation"]
    if not isinstance(rec, dict):
        fixes.append("FIX: 'record_reconciliation' must be an object.")
    else:
        for k in ["overall_record_status", "total_service_cost", "follow_up_required"]:
            if k not in rec:
                fixes.append(f"FIX: 'record_reconciliation' missing property '{k}'.")
        if "overall_record_status" in rec and rec["overall_record_status"] not in {"closed_and_certified", "pending_vendor_parts", "retest_required", "discrepancy_flagged"}:
            fixes.append("FIX: Invalid 'overall_record_status'.")
        if "follow_up_required" in rec and rec["follow_up_required"] not in {"yes", "no"}:
            fixes.append("FIX: Invalid 'follow_up_required'.")

    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    try:
        data = json.loads(output)
    except Exception as exc:
        return [f"FIX: Failed to parse JSON: {exc}"]

    fixes.extend(_validate_types_and_schema(data))
    return fixes


def _compare_exact(expected: Any, actual: Any, path: str) -> list[str]:
    errors: list[str] = []
    if type(expected) is not type(actual):
        if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
            if isinstance(expected, int) and isinstance(actual, float) and not actual.is_integer():
                return [f"FAIL: {path} expected integer {expected}, got float {actual}"]
        else:
            return [f"FAIL: {path} type mismatch: expected {type(expected).__name__}, got {type(actual).__name__}"]

    if isinstance(expected, dict):
        for key in expected:
            if key not in actual:
                errors.append(f"FAIL: Missing key '{path}.{key}'")
            else:
                errors.extend(_compare_exact(expected[key], actual[key], f"{path}.{key}"))
        for key in actual:
            if key not in expected:
                errors.append(f"FAIL: Extra key '{path}.{key}'")
    elif isinstance(expected, (int, float)):
        if math.isclose(float(expected), float(actual), rel_tol=1e-5, abs_tol=1e-5):
            pass
        else:
            errors.append(f"FAIL: Numerical difference at {path}: expected {expected}, got {actual}")
    else:
        if expected != actual:
            errors.append(f"FAIL: Value mismatch at {path}: expected '{expected}', got '{actual}'")
    return errors


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    actual = json.loads(output)
    expected = case["expected"]
    errors.extend(_compare_exact(expected, actual, "$"))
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
