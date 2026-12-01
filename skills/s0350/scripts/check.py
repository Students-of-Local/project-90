#!/usr/bin/env python3
"""Two-layer checker for s0350 monthly network report."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FIELDS = ["period", "total_devices", "devices_up", "uptime_percent", "incident_count", "status"]
STATUSES = {"healthy", "degraded", "critical"}


def _parse(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    try:
        data = json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be a JSON object."]
    return data, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, fixes = _parse(output)
    if data is None:
        return fixes
    for key in FIELDS:
        if key not in data:
            fixes.append(f"FIX: Missing required field '{key}'.")
    extra = set(data) - set(FIELDS)
    if extra:
        fixes.append(f"FIX: Remove unexpected fields: {sorted(extra)}.")
    if "status" in data and data["status"] not in STATUSES:
        fixes.append("FIX: 'status' must be one of healthy, degraded, critical.")
    for key in ("total_devices", "devices_up", "incident_count"):
        v = data.get(key)
        if key in data and (type(v) is not int):
            fixes.append(f"FIX: '{key}' must be an integer.")
    if "uptime_percent" in data and type(data["uptime_percent"]) not in (int, float):
        fixes.append("FIX: 'uptime_percent' must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    exp = case["expected"]
    for key in FIELDS:
        ev, gv = exp[key], data[key]
        if type(ev) is not type(gv):
            errors.append(f"FAIL: '{key}' has wrong JSON type.")
            continue
        if isinstance(ev, float):
            tol = 0.0005
            if abs(ev - gv) > tol:
                errors.append(f"FAIL: '{key}' expected {ev}, got {gv}.")
        elif ev != gv:
            errors.append(f"FAIL: '{key}' expected {ev!r}, got {gv!r}.")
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
