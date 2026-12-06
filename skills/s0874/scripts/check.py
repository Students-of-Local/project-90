from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

VALID_BP_STATUS = {"normal", "elevated", "hypertensive"}
VALID_APPETITE = {"poor", "fair", "good"}
VALID_AGITATION = {"calm", "mild", "moderate", "severe"}
VALID_SOCIAL = {"withdrawn", "participative", "disruptive"}
VALID_MOOD = {"depressed", "euthymic", "anxious", "labile"}
VALID_GOAL = {"regression", "stable", "improving"}
VALID_MEDS = {"full", "partial", "refused"}
VALID_THERAPY = {"yes", "no"}
VALID_DISCHARGE = {"not_ready", "pending_placement", "ready_for_discharge"}


def _is_int(val: Any) -> bool:
    if isinstance(val, bool):
        return False
    if isinstance(val, int):
        return True
    if isinstance(val, float) and val.is_integer():
        return True
    return False


def _is_num(val: Any) -> bool:
    if isinstance(val, bool):
        return False
    return isinstance(val, (int, float))


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]

    try:
        data = json.loads(output)
    except Exception as exc:
        return [f"FIX: Output is not valid JSON: {exc}"]

    if not isinstance(data, dict):
        return ["FIX: Root must be a JSON object."]

    required_top = [
        "patient_id",
        "patient_name",
        "shift_date",
        "vital_signs",
        "eating_habits",
        "behavior",
        "progress_notes",
        "treatments",
        "discharge_plans",
    ]
    for key in required_top:
        if key not in data:
            fixes.append(f"FIX: Missing required field '{key}'.")

    extra_keys = set(data.keys()) - set(required_top)
    if extra_keys:
        fixes.append(f"FIX: Unexpected extra fields in root: {sorted(extra_keys)}.")

    if fixes:
        return fixes

    if not isinstance(data["patient_id"], str) or not data["patient_id"].strip():
        fixes.append("FIX: 'patient_id' must be a non-empty string.")
    if not isinstance(data["patient_name"], str) or not data["patient_name"].strip():
        fixes.append("FIX: 'patient_name' must be a non-empty string.")
    if not isinstance(data["shift_date"], str) or not DATE_RE.match(data["shift_date"]):
        fixes.append("FIX: 'shift_date' must be in YYYY-MM-DD format.")

    vs = data.get("vital_signs")
    if not isinstance(vs, dict):
        fixes.append("FIX: 'vital_signs' must be an object.")
    else:
        vs_req = ["systolic_bp", "diastolic_bp", "heart_rate_bpm", "respiratory_rate_bpm", "temperature_f", "bp_status"]
        for k in vs_req:
            if k not in vs:
                fixes.append(f"FIX: Missing '{k}' in vital_signs.")
        for k in vs:
            if k not in vs_req:
                fixes.append(f"FIX: Unexpected key '{k}' in vital_signs.")
        if "systolic_bp" in vs and not _is_int(vs["systolic_bp"]):
            fixes.append("FIX: 'systolic_bp' must be an integer.")
        if "diastolic_bp" in vs and not _is_int(vs["diastolic_bp"]):
            fixes.append("FIX: 'diastolic_bp' must be an integer.")
        if "heart_rate_bpm" in vs and not _is_int(vs["heart_rate_bpm"]):
            fixes.append("FIX: 'heart_rate_bpm' must be an integer.")
        if "respiratory_rate_bpm" in vs and not _is_int(vs["respiratory_rate_bpm"]):
            fixes.append("FIX: 'respiratory_rate_bpm' must be an integer.")
        if "temperature_f" in vs and not _is_num(vs["temperature_f"]):
            fixes.append("FIX: 'temperature_f' must be a number.")
        if "bp_status" in vs and vs["bp_status"] not in VALID_BP_STATUS:
            fixes.append(f"FIX: 'bp_status' must be one of {sorted(VALID_BP_STATUS)}.")

    eh = data.get("eating_habits")
    if not isinstance(eh, dict):
        fixes.append("FIX: 'eating_habits' must be an object.")
    else:
        eh_req = ["meal_percentage_consumed", "fluid_intake_ml", "appetite_rating"]
        for k in eh_req:
            if k not in eh:
                fixes.append(f"FIX: Missing '{k}' in eating_habits.")
        for k in eh:
            if k not in eh_req:
                fixes.append(f"FIX: Unexpected key '{k}' in eating_habits.")
        if "meal_percentage_consumed" in eh and not _is_int(eh["meal_percentage_consumed"]):
            fixes.append("FIX: 'meal_percentage_consumed' must be an integer.")
        if "fluid_intake_ml" in eh and not _is_int(eh["fluid_intake_ml"]):
            fixes.append("FIX: 'fluid_intake_ml' must be an integer.")
        if "appetite_rating" in eh and eh["appetite_rating"] not in VALID_APPETITE:
            fixes.append(f"FIX: 'appetite_rating' must be one of {sorted(VALID_APPETITE)}.")

    beh = data.get("behavior")
    if not isinstance(beh, dict):
        fixes.append("FIX: 'behavior' must be an object.")
    else:
        beh_req = ["agitation_level", "social_interaction"]
        for k in beh_req:
            if k not in beh:
                fixes.append(f"FIX: Missing '{k}' in behavior.")
        for k in beh:
            if k not in beh_req:
                fixes.append(f"FIX: Unexpected key '{k}' in behavior.")
        if "agitation_level" in beh and beh["agitation_level"] not in VALID_AGITATION:
            fixes.append(f"FIX: 'agitation_level' must be one of {sorted(VALID_AGITATION)}.")
        if "social_interaction" in beh and beh["social_interaction"] not in VALID_SOCIAL:
            fixes.append(f"FIX: 'social_interaction' must be one of {sorted(VALID_SOCIAL)}.")

    pn = data.get("progress_notes")
    if not isinstance(pn, dict):
        fixes.append("FIX: 'progress_notes' must be an object.")
    else:
        pn_req = ["mood_affect", "goal_progress"]
        for k in pn_req:
            if k not in pn:
                fixes.append(f"FIX: Missing '{k}' in progress_notes.")
        for k in pn:
            if k not in pn_req:
                fixes.append(f"FIX: Unexpected key '{k}' in progress_notes.")
        if "mood_affect" in pn and pn["mood_affect"] not in VALID_MOOD:
            fixes.append(f"FIX: 'mood_affect' must be one of {sorted(VALID_MOOD)}.")
        if "goal_progress" in pn and pn["goal_progress"] not in VALID_GOAL:
            fixes.append(f"FIX: 'goal_progress' must be one of {sorted(VALID_GOAL)}.")

    tr = data.get("treatments")
    if not isinstance(tr, dict):
        fixes.append("FIX: 'treatments' must be an object.")
    else:
        tr_req = ["medication_adherence", "therapy_session_attended"]
        for k in tr_req:
            if k not in tr:
                fixes.append(f"FIX: Missing '{k}' in treatments.")
        for k in tr:
            if k not in tr_req:
                fixes.append(f"FIX: Unexpected key '{k}' in treatments.")
        if "medication_adherence" in tr and tr["medication_adherence"] not in VALID_MEDS:
            fixes.append(f"FIX: 'medication_adherence' must be one of {sorted(VALID_MEDS)}.")
        if "therapy_session_attended" in tr and tr["therapy_session_attended"] not in VALID_THERAPY:
            fixes.append(f"FIX: 'therapy_session_attended' must be one of {sorted(VALID_THERAPY)}.")

    dp = data.get("discharge_plans")
    if not isinstance(dp, dict):
        fixes.append("FIX: 'discharge_plans' must be an object.")
    else:
        dp_req = ["readiness_status"]
        for k in dp_req:
            if k not in dp:
                fixes.append(f"FIX: Missing '{k}' in discharge_plans.")
        for k in dp:
            if k not in dp_req:
                fixes.append(f"FIX: Unexpected key '{k}' in discharge_plans.")
        if "readiness_status" in dp and dp["readiness_status"] not in VALID_DISCHARGE:
            fixes.append(f"FIX: 'readiness_status' must be one of {sorted(VALID_DISCHARGE)}.")

    return fixes


def _compare_values(path: str, actual: Any, expected: Any) -> list[str]:
    errors: list[str] = []
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return [f"FAIL: {path} type mismatch: expected object, got {type(actual).__name__}"]
        if set(actual.keys()) != set(expected.keys()):
            return [f"FAIL: {path} keys mismatch: expected {sorted(expected.keys())}, got {sorted(actual.keys())}"]
        for k in expected:
            errors.extend(_compare_values(f"{path}.{k}" if path else k, actual[k], expected[k]))
        return errors

    if isinstance(expected, bool):
        if not isinstance(actual, bool) or actual != expected:
            return [f"FAIL: {path} value mismatch: expected {expected}, got {actual}"]
        return []

    if isinstance(expected, int) and not isinstance(expected, bool):
        if isinstance(actual, bool) or not _is_int(actual):
            return [f"FAIL: {path} type mismatch: expected int, got {type(actual).__name__}"]
        if int(actual) != expected:
            return [f"FAIL: {path} value mismatch: expected {expected}, got {actual}"]
        return []

    if isinstance(expected, float):
        if isinstance(actual, bool) or not _is_num(actual):
            return [f"FAIL: {path} type mismatch: expected number, got {type(actual).__name__}"]
        if not math.isclose(float(actual), expected, abs_tol=1e-4):
            return [f"FAIL: {path} value mismatch: expected {expected}, got {actual}"]
        return []

    if isinstance(expected, str):
        if not isinstance(actual, str):
            return [f"FAIL: {path} type mismatch: expected str, got {type(actual).__name__}"]
        if actual != expected:
            return [f"FAIL: {path} value mismatch: expected {expected!r}, got {actual!r}"]
        return []

    if actual != expected:
        return [f"FAIL: {path} value mismatch: expected {expected!r}, got {actual!r}"]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    data = json.loads(output)
    expected = case.get("expected")
    if expected is None:
        return ["FAIL: Missing 'expected' in test case."]

    return _compare_values("", data, expected)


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
