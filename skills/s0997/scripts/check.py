from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED_TIERS = {"basic", "preventive_maintenance", "comprehensive_calibration", "none"}
ALLOWED_STATUS = {"on_schedule", "delayed", "expedited"}
ALLOWED_WARRANTY = {"manufacturer_standard", "extended_limited", "full_system"}
ALLOWED_CERTS = {"iso_17025", "glp_gmp", "ce_ivd", "rohs_reach", "none"}
ALLOWED_HAZMAT = {"non_hazardous", "class_7_radioactive", "class_8_corrosive", "class_9_misc_dry_ice"}
ALLOWED_CHANNELS = {"email", "customer_portal", "electronic_data_interchange"}


def _is_valid_date(val: Any) -> bool:
    if not isinstance(val, str):
        return False
    try:
        datetime.date.fromisoformat(val)
        return len(val) == 10 and val[4] == "-" and val[7] == "-"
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
        return ["FIX: Root must be an object."]

    req_keys = {
        "order_id",
        "customer_name",
        "customer_contact_email",
        "estimated_delivery_date",
        "delivery_status",
        "shipping_carrier",
        "tracking_reference",
        "service_contract",
        "warranty",
        "regulatory_compliance",
        "notification_channel",
        "communication_status",
    }
    missing = req_keys - set(data.keys())
    if missing:
        fixes.append(f"FIX: Missing required keys: {sorted(missing)}")

    extra = set(data.keys()) - req_keys
    if extra:
        fixes.append(f"FIX: Unexpected extra keys: {sorted(extra)}")

    if not isinstance(data.get("order_id"), str):
        fixes.append("FIX: order_id must be a string.")
    if not isinstance(data.get("customer_name"), str):
        fixes.append("FIX: customer_name must be a string.")
    if not isinstance(data.get("customer_contact_email"), str):
        fixes.append("FIX: customer_contact_email must be a string.")
    if not isinstance(data.get("shipping_carrier"), str):
        fixes.append("FIX: shipping_carrier must be a string.")
    if not isinstance(data.get("tracking_reference"), str):
        fixes.append("FIX: tracking_reference must be a string.")

    if not _is_valid_date(data.get("estimated_delivery_date")):
        fixes.append("FIX: estimated_delivery_date must be YYYY-MM-DD date.")

    if data.get("delivery_status") not in ALLOWED_STATUS:
        fixes.append(f"FIX: delivery_status must be one of {sorted(ALLOWED_STATUS)}.")

    sc = data.get("service_contract")
    if not isinstance(sc, dict):
        fixes.append("FIX: service_contract must be an object.")
    else:
        sc_keys = {"contract_tier", "response_time_hours", "service_start_date", "service_end_date"}
        if set(sc.keys()) != sc_keys:
            fixes.append(f"FIX: service_contract keys must match exactly {sorted(sc_keys)}.")
        if sc.get("contract_tier") not in ALLOWED_TIERS:
            fixes.append("FIX: contract_tier is invalid.")
        if not isinstance(sc.get("response_time_hours"), int) or isinstance(sc.get("response_time_hours"), bool):
            fixes.append("FIX: response_time_hours must be an integer.")
        if not _is_valid_date(sc.get("service_start_date")):
            fixes.append("FIX: service_start_date must be YYYY-MM-DD.")
        if not _is_valid_date(sc.get("service_end_date")):
            fixes.append("FIX: service_end_date must be YYYY-MM-DD.")

    w = data.get("warranty")
    if not isinstance(w, dict):
        fixes.append("FIX: warranty must be an object.")
    else:
        w_keys = {"warranty_type", "coverage_months", "warranty_expiration_date"}
        if set(w.keys()) != w_keys:
            fixes.append(f"FIX: warranty keys must match exactly {sorted(w_keys)}.")
        if w.get("warranty_type") not in ALLOWED_WARRANTY:
            fixes.append("FIX: warranty_type is invalid.")
        if not isinstance(w.get("coverage_months"), int) or isinstance(w.get("coverage_months"), bool):
            fixes.append("FIX: coverage_months must be an integer.")
        if not _is_valid_date(w.get("warranty_expiration_date")):
            fixes.append("FIX: warranty_expiration_date must be YYYY-MM-DD.")

    rc = data.get("regulatory_compliance")
    if not isinstance(rc, dict):
        fixes.append("FIX: regulatory_compliance must be an object.")
    else:
        rc_keys = {"certification", "hazmat_classification"}
        if set(rc.keys()) != rc_keys:
            fixes.append(f"FIX: regulatory_compliance keys must match exactly {sorted(rc_keys)}.")
        if rc.get("certification") not in ALLOWED_CERTS:
            fixes.append("FIX: certification is invalid.")
        if rc.get("hazmat_classification") not in ALLOWED_HAZMAT:
            fixes.append("FIX: hazmat_classification is invalid.")

    if data.get("notification_channel") not in ALLOWED_CHANNELS:
        fixes.append(f"FIX: notification_channel must be one of {sorted(ALLOWED_CHANNELS)}.")

    if data.get("communication_status") != "notice_prepared":
        fixes.append("FIX: communication_status must be 'notice_prepared'.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    expected = case.get("expected")
    if expected is None:
        return errors

    try:
        actual = json.loads(output)
    except Exception:
        return ["FAIL: cannot parse JSON in grade."]

    # Deep comparison ensuring exact types and values
    def _compare(exp: Any, act: Any, path: str) -> list[str]:
        errs: list[str] = []
        if type(exp) is not type(act):
            return [f"FAIL: Type mismatch at {path}: expected {type(exp).__name__}, got {type(act).__name__}"]
        if isinstance(exp, dict):
            if set(exp.keys()) != set(act.keys()):
                return [f"FAIL: Key mismatch at {path}: expected {sorted(exp.keys())}, got {sorted(act.keys())}"]
            for k in exp:
                errs.extend(_compare(exp[k], act[k], f"{path}.{k}"))
        elif isinstance(exp, list):
            if len(exp) != len(act):
                return [f"FAIL: Length mismatch at {path}: expected {len(exp)}, got {len(act)}"]
            for i, (e_item, a_item) in enumerate(zip(exp, act)):
                errs.extend(_compare(e_item, a_item, f"{path}[{i}]"))
        elif isinstance(exp, (int, float)):
            if isinstance(exp, bool) or isinstance(act, bool):
                if exp is not act:
                    errs.append(f"FAIL: Value mismatch at {path}: expected {exp}, got {act}")
            elif isinstance(exp, int):
                if exp != act:
                    errs.append(f"FAIL: Integer value mismatch at {path}: expected {exp}, got {act}")
            else:
                if abs(exp - act) > 1e-4:
                    errs.append(f"FAIL: Float value mismatch at {path}: expected {exp}, got {act}")
        else:
            if exp != act:
                errs.append(f"FAIL: String mismatch at {path}: expected {exp!r}, got {act!r}")
        return errs

    grade_errs = _compare(expected, actual, "root")
    return grade_errs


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
