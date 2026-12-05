from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _is_int(val: Any) -> bool:
    if isinstance(val, bool):
        return False
    if isinstance(val, int):
        return True
    if isinstance(val, float) and val.is_integer():
        return True
    return False


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    stripped = output.strip()
    if not stripped:
        return ["FIX: Output is empty."]
    try:
        data = json.loads(stripped)
    except Exception as exc:
        return [f"FIX: Output is not valid JSON: {exc}"]

    if not isinstance(data, dict):
        return ["FIX: Root must be a JSON object."]

    required_keys = [
        "batch_id",
        "total_items_processed",
        "items",
        "schedule_conflict_detected",
        "total_proofreading_errors",
    ]
    for k in required_keys:
        if k not in data:
            fixes.append(f"FIX: Missing required field '{k}'.")

    if fixes:
        return fixes

    if not isinstance(data["batch_id"], str):
        fixes.append("FIX: 'batch_id' must be a string.")
    if not _is_int(data["total_items_processed"]):
        fixes.append("FIX: 'total_items_processed' must be an integer.")
    if not isinstance(data["items"], list):
        fixes.append("FIX: 'items' must be an array.")
    if data["schedule_conflict_detected"] not in ["yes", "no"]:
        fixes.append("FIX: 'schedule_conflict_detected' must be 'yes' or 'no'.")
    if not _is_int(data["total_proofreading_errors"]):
        fixes.append("FIX: 'total_proofreading_errors' must be an integer.")

    if isinstance(data["items"], list):
        item_keys = [
            "item_id",
            "duty_type",
            "action_status",
            "detected_error_count",
            "routing_destination",
            "scheduled_slot_iso",
        ]
        valid_statuses = ["completed", "flagged_for_review", "deferred"]
        for idx, item in enumerate(data["items"]):
            if not isinstance(item, dict):
                fixes.append(f"FIX: items[{idx}] must be an object.")
                continue
            for ik in item_keys:
                if ik not in item:
                    fixes.append(f"FIX: items[{idx}] missing '{ik}'.")
            if "action_status" in item and item["action_status"] not in valid_statuses:
                fixes.append(f"FIX: items[{idx}].action_status invalid enum.")
            if "detected_error_count" in item and not _is_int(item["detected_error_count"]):
                fixes.append(f"FIX: items[{idx}].detected_error_count must be integer.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    expected = case.get("expected")
    if expected is None:
        return ["FAIL: Missing expected answer in case."]

    data = json.loads(output.strip())

    if data.get("batch_id") != expected.get("batch_id"):
        return [f"FAIL: batch_id mismatch: got {data.get('batch_id')}, expected {expected.get('batch_id')}"]

    if int(data.get("total_items_processed", -1)) != int(expected.get("total_items_processed", -2)):
        return ["FAIL: total_items_processed mismatch"]

    if data.get("schedule_conflict_detected") != expected.get("schedule_conflict_detected"):
        return ["FAIL: schedule_conflict_detected mismatch"]

    if int(data.get("total_proofreading_errors", -1)) != int(expected.get("total_proofreading_errors", -2)):
        return ["FAIL: total_proofreading_errors mismatch"]

    exp_items = expected.get("items", [])
    got_items = data.get("items", [])
    if len(exp_items) != len(got_items):
        return [f"FAIL: items length mismatch: got {len(got_items)}, expected {len(exp_items)}"]

    for idx, (exp_i, got_i) in enumerate(zip(exp_items, got_items)):
        if exp_i.get("item_id") != got_i.get("item_id"):
            return [f"FAIL: items[{idx}].item_id mismatch"]
        if exp_i.get("duty_type") != got_i.get("duty_type"):
            return [f"FAIL: items[{idx}].duty_type mismatch"]
        if exp_i.get("action_status") != got_i.get("action_status"):
            return [f"FAIL: items[{idx}].action_status mismatch"]
        if int(exp_i.get("detected_error_count", 0)) != int(got_i.get("detected_error_count", -1)):
            return [f"FAIL: items[{idx}].detected_error_count mismatch"]
        if exp_i.get("routing_destination") != got_i.get("routing_destination"):
            return [f"FAIL: items[{idx}].routing_destination mismatch"]
        if exp_i.get("scheduled_slot_iso") != got_i.get("scheduled_slot_iso"):
            return [f"FAIL: items[{idx}].scheduled_slot_iso mismatch"]

    return []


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
