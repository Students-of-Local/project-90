#!/usr/bin/env python3
"""Two-layer checker for s1468: duty-log and service-status maintenance."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

LIMIT_STATUSES = {"within_limits", "at_limit", "limit_exceeded"}
SERVICE_STATUSES = {"serviceable", "repair_pending", "out_of_service"}


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except Exception:
        return None


def _close(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) < 0.005


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object with no fences or prose."]
    for key in ("driver", "vehicle_unit", "duty_log", "service_status"):
        if key not in obj:
            fixes.append(f"FIX: Missing key '{key}'.")
    if isinstance(obj.get("duty_log"), list):
        for i, row in enumerate(obj["duty_log"]):
            if not isinstance(row, dict):
                fixes.append(f"FIX: duty_log[{i}] must be an object.")
                continue
            if row.get("limit_status") not in LIMIT_STATUSES:
                fixes.append(f"FIX: duty_log[{i}].limit_status must be one of {sorted(LIMIT_STATUSES)}.")
    st = obj.get("service_status")
    if isinstance(st, dict) and st.get("status") not in SERVICE_STATUSES:
        fixes.append(f"FIX: service_status.status must be one of {sorted(SERVICE_STATUSES)}.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = _parse(output)
    if got.get("driver") != exp["driver"]:
        errors.append("FAIL: driver mismatch.")
    if got.get("vehicle_unit") != exp["vehicle_unit"]:
        errors.append("FAIL: vehicle_unit mismatch.")
    if not isinstance(got.get("duty_log"), list) or len(got["duty_log"]) != len(exp["duty_log"]):
        errors.append("FAIL: duty_log length mismatch.")
    else:
        for i, (g, e) in enumerate(zip(got["duty_log"], exp["duty_log"])):
            if g.get("date") != e["date"]:
                errors.append(f"FAIL: duty_log[{i}].date mismatch.")
            for k in ("driving_hours", "on_duty_not_driving_hours", "off_duty_hours"):
                if not _close(g.get(k), e[k]):
                    errors.append(f"FAIL: duty_log[{i}].{k} mismatch.")
            if g.get("limit_status") != e["limit_status"]:
                errors.append(f"FAIL: duty_log[{i}].limit_status mismatch.")
    st, est = got.get("service_status", {}), exp["service_status"]
    if st.get("status") != est["status"]:
        errors.append("FAIL: service_status.status mismatch.")
    if st.get("last_service_date") != est["last_service_date"]:
        errors.append("FAIL: last_service_date mismatch.")
    if type(st.get("open_defects")) is not int or st.get("open_defects") != est["open_defects"]:
        errors.append("FAIL: open_defects mismatch.")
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
