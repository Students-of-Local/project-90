from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ALLOWED_ROLES = {"conductor", "yardmaster"}
ALLOWED_EVENT_TYPES = {"accident", "unscheduled_stop", "delay"}
ALLOWED_CAUSES = {"equipment_failure", "track_obstruction", "signal_failure", "medical_emergency", "dispatcher_hold"}
ALLOWED_BOOL = {"yes", "no"}

ISO_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def _validate_structure(data: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ["FIX: Root output must be a JSON object."]

    required_top = ["report_id", "reporting_role", "train_id", "subdivision", "events", "total_delay_minutes", "incident_summary"]
    for key in required_top:
        if key not in data:
            fixes.append(f"FIX: Missing required field '{key}'.")

    allowed_top_keys = set(required_top)
    for key in data:
        if key not in allowed_top_keys:
            fixes.append(f"FIX: Unexpected extra field '{key}'.")

    if fixes:
        return fixes

    if not isinstance(data["report_id"], str) or isinstance(data["report_id"], bool):
        fixes.append("FIX: 'report_id' must be a string.")
    if data["reporting_role"] not in ALLOWED_ROLES:
        fixes.append(f"FIX: 'reporting_role' must be one of {sorted(ALLOWED_ROLES)}.")
    if not isinstance(data["train_id"], str) or isinstance(data["train_id"], bool):
        fixes.append("FIX: 'train_id' must be a string.")
    if not isinstance(data["subdivision"], str) or isinstance(data["subdivision"], bool):
        fixes.append("FIX: 'subdivision' must be a string.")

    if not isinstance(data["total_delay_minutes"], int) or isinstance(data["total_delay_minutes"], bool):
        fixes.append("FIX: 'total_delay_minutes' must be an integer.")
    elif data["total_delay_minutes"] < 0:
        fixes.append("FIX: 'total_delay_minutes' cannot be negative.")

    if not isinstance(data["events"], list):
        fixes.append("FIX: 'events' must be an array of objects.")
    else:
        event_req = ["log_id", "event_type", "location_mp", "start_time", "end_time", "delay_minutes", "primary_cause", "fra_reportable"]
        event_req_set = set(event_req)
        for idx, ev in enumerate(data["events"]):
            if not isinstance(ev, dict):
                fixes.append(f"FIX: events[{idx}] must be an object.")
                continue
            for ek in event_req:
                if ek not in ev:
                    fixes.append(f"FIX: Missing '{ek}' in events[{idx}].")
            for ek in ev:
                if ek not in event_req_set:
                    fixes.append(f"FIX: Unexpected key '{ek}' in events[{idx}].")
            if "event_type" in ev and ev["event_type"] not in ALLOWED_EVENT_TYPES:
                fixes.append(f"FIX: events[{idx}].event_type invalid.")
            if "primary_cause" in ev and ev["primary_cause"] not in ALLOWED_CAUSES:
                fixes.append(f"FIX: events[{idx}].primary_cause invalid.")
            if "fra_reportable" in ev and ev["fra_reportable"] not in ALLOWED_BOOL:
                fixes.append(f"FIX: events[{idx}].fra_reportable must be 'yes' or 'no'.")
            if "start_time" in ev and (not isinstance(ev["start_time"], str) or not ISO_DATETIME_RE.match(ev["start_time"])):
                fixes.append(f"FIX: events[{idx}].start_time must be ISO UTC date-time string.")
            if "end_time" in ev and (not isinstance(ev["end_time"], str) or not ISO_DATETIME_RE.match(ev["end_time"])):
                fixes.append(f"FIX: events[{idx}].end_time must be ISO UTC date-time string.")
            if "delay_minutes" in ev and (not isinstance(ev["delay_minutes"], int) or isinstance(ev["delay_minutes"], bool) or ev["delay_minutes"] < 0):
                fixes.append(f"FIX: events[{idx}].delay_minutes must be a non-negative integer.")
            if "log_id" in ev and (not isinstance(ev["log_id"], str) or isinstance(ev["log_id"], bool)):
                fixes.append(f"FIX: events[{idx}].log_id must be a string.")
            if "location_mp" in ev and (not isinstance(ev["location_mp"], str) or isinstance(ev["location_mp"], bool)):
                fixes.append(f"FIX: events[{idx}].location_mp must be a string.")

    summary = data.get("incident_summary")
    if not isinstance(summary, dict):
        fixes.append("FIX: 'incident_summary' must be an object.")
    else:
        sum_req = ["has_accident", "has_unscheduled_stop", "has_delay", "total_fra_reportable_events"]
        sum_req_set = set(sum_req)
        for sk in sum_req:
            if sk not in summary:
                fixes.append(f"FIX: Missing '{sk}' in incident_summary.")
        for sk in summary:
            if sk not in sum_req_set:
                fixes.append(f"FIX: Unexpected key '{sk}' in incident_summary.")
        for bk in ["has_accident", "has_unscheduled_stop", "has_delay"]:
            if bk in summary and summary[bk] not in ALLOWED_BOOL:
                fixes.append(f"FIX: incident_summary.{bk} must be 'yes' or 'no'.")
        if "total_fra_reportable_events" in summary:
            v = summary["total_fra_reportable_events"]
            if not isinstance(v, int) or isinstance(v, bool) or v < 0:
                fixes.append("FIX: incident_summary.total_fra_reportable_events must be non-negative integer.")

    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    trimmed = output.strip()
    if not trimmed:
        return ["FIX: Output is empty."]

    try:
        data = json.loads(trimmed)
    except Exception as exc:
        return [f"FIX: Failed to parse JSON: {exc}"]

    return _validate_structure(data)


def _deep_compare(expected: Any, actual: Any, path: str = "") -> list[str]:
    diffs: list[str] = []
    if type(expected) is not type(actual):
        # check whole-number float allowed for integer
        if isinstance(expected, int) and isinstance(actual, float) and actual.is_integer() and not isinstance(actual, bool):
            actual = int(actual)
        else:
            return [f"FAIL: Type mismatch at {path or 'root'}: expected {type(expected).__name__}, got {type(actual).__name__}"]

    if isinstance(expected, dict):
        if set(expected.keys()) != set(actual.keys()):
            return [f"FAIL: Key mismatch at {path or 'root'}: expected {sorted(expected.keys())}, got {sorted(actual.keys())}"]
        for k in sorted(expected.keys()):
            sub_path = f"{path}.{k}" if path else k
            diffs.extend(_deep_compare(expected[k], actual[k], sub_path))
    elif isinstance(expected, list):
        if len(expected) != len(actual):
            return [f"FAIL: Length mismatch at {path}: expected {len(expected)}, got {len(actual)}"]
        for i, (exp_item, act_item) in enumerate(zip(expected, actual)):
            diffs.extend(_deep_compare(exp_item, act_item, f"{path}[{i}]"))
    elif isinstance(expected, str):
        if expected != actual:
            diffs.append(f"FAIL: Value mismatch at {path}: expected '{expected}', got '{actual}'")
    elif isinstance(expected, (int, float)):
        if isinstance(expected, int) and isinstance(actual, int):
            if expected != actual:
                diffs.append(f"FAIL: Integer mismatch at {path}: expected {expected}, got {actual}")
        else:
            if abs(float(expected) - float(actual)) > 1e-4:
                diffs.append(f"FAIL: Number mismatch at {path}: expected {expected}, got {actual}")
    elif isinstance(expected, bool):
        if expected is not actual:
            diffs.append(f"FAIL: Boolean mismatch at {path}: expected {expected}, got {actual}")
    return diffs


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    expected = case.get("expected")
    if expected is None:
        return ["FAIL: Missing expected answer in case."]

    data = json.loads(output.strip())
    diffs = _deep_compare(expected, data)
    return diffs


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
