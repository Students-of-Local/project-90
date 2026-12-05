from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]

    try:
        data = json.loads(output)
    except Exception as exc:
        return [f"FIX: Output is not valid JSON: {exc}"]

    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]

    required_keys = [
        "request_id",
        "customer_name",
        "customer_type",
        "delivery_method",
        "matching_stations_count",
        "deliverable_status",
        "station_results",
        "total_records_delivered",
    ]
    for key in required_keys:
        if key not in data:
            fixes.append(f"FIX: Missing required field '{key}'.")

    if fixes:
        return fixes

    if not isinstance(data.get("request_id"), str):
        fixes.append("FIX: 'request_id' must be a string.")
    if not isinstance(data.get("customer_name"), str):
        fixes.append("FIX: 'customer_name' must be a string.")

    valid_cust_types = ["contractor", "government_entity", "public_member"]
    if data.get("customer_type") not in valid_cust_types:
        fixes.append(f"FIX: 'customer_type' must be one of {valid_cust_types}.")

    valid_delivery = ["email_attachment", "secure_portal", "ftp_push", "hardcopy_mail"]
    if data.get("delivery_method") not in valid_delivery:
        fixes.append(f"FIX: 'delivery_method' must be one of {valid_delivery}.")

    if not isinstance(data.get("matching_stations_count"), int) or isinstance(data.get("matching_stations_count"), bool):
        fixes.append("FIX: 'matching_stations_count' must be an integer.")

    valid_status = ["fulfilled", "no_matching_data"]
    if data.get("deliverable_status") not in valid_status:
        fixes.append(f"FIX: 'deliverable_status' must be one of {valid_status}.")

    if not isinstance(data.get("total_records_delivered"), int) or isinstance(data.get("total_records_delivered"), bool):
        fixes.append("FIX: 'total_records_delivered' must be an integer.")

    if not isinstance(data.get("station_results"), list):
        fixes.append("FIX: 'station_results' must be a list.")
    else:
        for idx, st in enumerate(data["station_results"]):
            if not isinstance(st, dict):
                fixes.append(f"FIX: station_results[{idx}] must be an object.")
                continue
            for k in ["station_id", "station_name", "matches_basin", "available_parameters", "station_status"]:
                if k not in st:
                    fixes.append(f"FIX: station_results[{idx}] missing '{k}'.")
            if st.get("matches_basin") not in ["yes", "no"]:
                fixes.append(f"FIX: station_results[{idx}].matches_basin must be 'yes' or 'no'.")
            if st.get("station_status") not in ["active", "inactive"]:
                fixes.append(f"FIX: station_results[{idx}].station_status must be 'active' or 'inactive'.")
            if not isinstance(st.get("available_parameters"), list):
                fixes.append(f"FIX: station_results[{idx}].available_parameters must be a list.")
            else:
                for p_idx, p in enumerate(st["available_parameters"]):
                    if not isinstance(p, dict):
                        fixes.append(f"FIX: station_results[{idx}].available_parameters[{p_idx}] must be an object.")
                        continue
                    for pk in ["parameter_code", "parameter_name", "is_requested", "record_count"]:
                        if pk not in p:
                            fixes.append(f"FIX: parameter[{p_idx}] missing '{pk}'.")
                    if p.get("is_requested") not in ["yes", "no"]:
                        fixes.append(f"FIX: parameter[{p_idx}].is_requested must be 'yes' or 'no'.")
                    if not isinstance(p.get("record_count"), int) or isinstance(p.get("record_count"), bool):
                        fixes.append(f"FIX: parameter[{p_idx}].record_count must be an integer.")

    return fixes


def _compare_values(path: str, actual: Any, expected: Any) -> list[str]:
    errors: list[str] = []
    if type(actual) != type(expected):
        return [f"FAIL: Type mismatch at {path}: expected {type(expected).__name__}, got {type(actual).__name__}"]

    if isinstance(expected, dict):
        if set(actual.keys()) != set(expected.keys()):
            return [f"FAIL: Key set mismatch at {path}: expected {sorted(expected.keys())}, got {sorted(actual.keys())}"]
        for k in expected:
            errors.extend(_compare_values(f"{path}.{k}", actual[k], expected[k]))
    elif isinstance(expected, list):
        if len(actual) != len(expected):
            return [f"FAIL: List length mismatch at {path}: expected {len(expected)}, got {len(actual)}"]
        for i, (act_elem, exp_elem) in enumerate(zip(actual, expected)):
            errors.extend(_compare_values(f"{path}[{i}]", act_elem, exp_elem))
    elif isinstance(expected, (int, float)) and not isinstance(expected, bool):
        if abs(actual - expected) > 1e-6:
            errors.append(f"FAIL: Numeric mismatch at {path}: expected {expected}, got {actual}")
    else:
        if actual != expected:
            errors.append(f"FAIL: Value mismatch at {path}: expected {expected!r}, got {actual!r}")
    return errors


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    expected = case.get("expected")
    if expected is None:
        return ["FAIL: Missing expected answer in case."]

    actual = json.loads(output)
    errors.extend(_compare_values("$", actual, expected))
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
