#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    try:
        data = json.loads(output)
    except Exception:
        return ["FIX: Output must be a single JSON object with no fences or prose."]
    if not isinstance(data, dict):
        return ["FIX: Top-level value must be a JSON object."]
    if set(data.keys()) != {"assignments", "total_units"}:
        fixes.append("FIX: Top-level keys must be exactly assignments and total_units.")
    assignments = data.get("assignments")
    if not isinstance(assignments, list):
        fixes.append("FIX: assignments must be an array.")
        return fixes
    for a in assignments:
        if not isinstance(a, dict) or set(a.keys()) != {"worker", "machine", "units", "status"}:
            fixes.append("FIX: Each assignment needs exactly worker, machine, units, status.")
            break
        if type(a["units"]) is not int:
            fixes.append("FIX: units must be an integer.")
            break
        if a["status"] not in ("on_schedule", "at_risk", "delayed"):
            fixes.append("FIX: status must be on_schedule, at_risk, or delayed.")
            break
    if type(data.get("total_units")) is not int:
        fixes.append("FIX: total_units must be an integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got = json.loads(output)
    exp = case["expected"]
    if got != exp:
        errors.append("FAIL: output does not match expected assignments and total.")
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
