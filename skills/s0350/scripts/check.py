from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any


REQUIRED_KEYS = [
    "reporting_month",
    "network_zone",
    "uptime_percent",
    "sla_met",
    "total_incidents",
    "avg_latency_ms",
    "packet_loss_percent",
    "health_status",
]

VALID_HEALTH = ["optimal", "degraded", "critical"]


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    trimmed = output.strip()
    if not trimmed:
        fixes.append("FIX: Output is empty.")
        return fixes

    try:
        parsed = json.loads(trimmed)
    except Exception as exc:
        fixes.append(f"FIX: Output is not valid JSON: {exc}")
        return fixes

    if not isinstance(parsed, dict):
        fixes.append("FIX: Output must be a JSON object.")
        return fixes

    for key in REQUIRED_KEYS:
        if key not in parsed:
            fixes.append(f"FIX: Missing required key '{key}'.")

    for key in parsed:
        if key not in REQUIRED_KEYS:
            fixes.append(f"FIX: Unexpected key '{key}'.")

    if fixes:
        return fixes

    if not isinstance(parsed["reporting_month"], str):
        fixes.append("FIX: 'reporting_month' must be a string.")
    if not isinstance(parsed["network_zone"], str):
        fixes.append("FIX: 'network_zone' must be a string.")
    if not isinstance(parsed["uptime_percent"], (int, float)) or isinstance(parsed["uptime_percent"], bool):
        fixes.append("FIX: 'uptime_percent' must be a number.")
    if not isinstance(parsed["sla_met"], bool):
        fixes.append("FIX: 'sla_met' must be a boolean.")
    if not isinstance(parsed["total_incidents"], int) or isinstance(parsed["total_incidents"], bool):
        fixes.append("FIX: 'total_incidents' must be an integer.")
    if not isinstance(parsed["avg_latency_ms"], (int, float)) or isinstance(parsed["avg_latency_ms"], bool):
        fixes.append("FIX: 'avg_latency_ms' must be a number.")
    if not isinstance(parsed["packet_loss_percent"], (int, float)) or isinstance(parsed["packet_loss_percent"], bool):
        fixes.append("FIX: 'packet_loss_percent' must be a number.")
    if parsed["health_status"] not in VALID_HEALTH:
        fixes.append(f"FIX: 'health_status' must be one of {VALID_HEALTH}.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    expected = case.get("expected")
    if expected is None:
        return errors

    try:
        parsed = json.loads(output.strip())
    except Exception:
        return ["FAIL: Could not re-parse output during grading."]

    if type(parsed) is not dict:
        return ["FAIL: parsed output is not a dict."]

    if set(parsed.keys()) != set(expected.keys()):
        return [f"FAIL: Key mismatch. Expected {set(expected.keys())}, got {set(parsed.keys())}"]

    # Exact string and enum checks
    for str_key in ["reporting_month", "network_zone", "health_status"]:
        if type(parsed[str_key]) is not str:
            return [f"FAIL: '{str_key}' type mismatch."]
        if parsed[str_key] != expected[str_key]:
            return [f"FAIL: '{str_key}' value mismatch. Expected '{expected[str_key]}', got '{parsed[str_key]}'"]

    # Boolean check
    if type(parsed["sla_met"]) is not bool:
        return ["FAIL: 'sla_met' is not boolean."]
    if parsed["sla_met"] != expected["sla_met"]:
        return [f"FAIL: 'sla_met' mismatch. Expected {expected['sla_met']}, got {parsed['sla_met']}"]

    # Integer check
    if type(parsed["total_incidents"]) is not int:
        return ["FAIL: 'total_incidents' must be an integer."]
    if parsed["total_incidents"] != expected["total_incidents"]:
        return [f"FAIL: 'total_incidents' mismatch. Expected {expected['total_incidents']}, got {parsed['total_incidents']}"]

    # Numeric float comparisons with strict tolerance smaller than one unit of the last written digit
    # uptime_percent written to 4 decimal places (unit 0.0001 -> tol 0.00005)
    if not (isinstance(parsed["uptime_percent"], (float, int)) and not isinstance(parsed["uptime_percent"], bool)):
        return ["FAIL: 'uptime_percent' must be a float."]
    if abs(float(parsed["uptime_percent"]) - float(expected["uptime_percent"])) > 0.00005:
        return [f"FAIL: 'uptime_percent' mismatch. Expected {expected['uptime_percent']}, got {parsed['uptime_percent']}"]

    # avg_latency_ms written to 2 decimal places (unit 0.01 -> tol 0.005)
    if not (isinstance(parsed["avg_latency_ms"], (float, int)) and not isinstance(parsed["avg_latency_ms"], bool)):
        return ["FAIL: 'avg_latency_ms' must be a float."]
    if abs(float(parsed["avg_latency_ms"]) - float(expected["avg_latency_ms"])) > 0.005:
        return [f"FAIL: 'avg_latency_ms' mismatch. Expected {expected['avg_latency_ms']}, got {parsed['avg_latency_ms']}"]

    # packet_loss_percent written to 2 decimal places (unit 0.01 -> tol 0.005)
    if not (isinstance(parsed["packet_loss_percent"], (float, int)) and not isinstance(parsed["packet_loss_percent"], bool)):
        return ["FAIL: 'packet_loss_percent' must be a float."]
    if abs(float(parsed["packet_loss_percent"]) - float(expected["packet_loss_percent"])) > 0.005:
        return [f"FAIL: 'packet_loss_percent' mismatch. Expected {expected['packet_loss_percent']}, got {parsed['packet_loss_percent']}"]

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
