#!/usr/bin/env python3
"""Two-layer checker for s0088 treasury reserve and cash-flow monitoring."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = ("meets", "below", "exceeds")
KEYS = ["entity", "period", "reserve_checks", "cash_flow_compliant", "all_requirements_met"]


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except (ValueError, TypeError) as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def _structure(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys entity, period, reserve_checks, cash_flow_compliant, all_requirements_met.")
    for k in ("cash_flow_compliant", "all_requirements_met"):
        if k in obj and not isinstance(obj[k], bool):
            fixes.append(f"FIX: {k} must be a JSON boolean true or false.")
    rc = obj.get("reserve_checks")
    if not isinstance(rc, list):
        fixes.append("FIX: reserve_checks must be an array.")
    else:
        for item in rc:
            if not isinstance(item, dict) or set(item.keys()) != {"name", "status"}:
                fixes.append("FIX: each reserve_checks item must have exactly name and status.")
                break
            if item.get("status") not in STATUSES:
                fixes.append(f"FIX: status must be one of meets, below, exceeds (got {item.get('status')!r}).")
                break
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    return _structure(obj)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        if obj.get(k) != exp.get(k):
            if k == "reserve_checks":
                errors.append(f"FAIL: reserve_checks differs (got {obj.get(k)!r}, expected {exp.get(k)!r}).")
            else:
                errors.append(f"FAIL: {k} differs (got {obj.get(k)!r}, expected {exp.get(k)!r}).")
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
