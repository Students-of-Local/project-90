#!/usr/bin/env python3
"""Deterministic two-layer checker for skill s0598."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["commitment_no", "parcel_id", "vested_owner", "policy_amount", "exceptions", "requirements", "status"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        data = json.loads(output)
    except Exception:
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be a JSON object."]
    return data, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, fixes = _parse(output)
    if data is None:
        return fixes
    for key in REQUIRED:
        if key not in data:
            fixes.append(f"FIX: Missing key {key}.")
    if set(data) - set(REQUIRED):
        fixes.append("FIX: Remove keys not in the schema.")
    if data.get("status") not in ("clear", "open_items"):
        fixes.append("FIX: status must be clear or open_items.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    exp = case["expected"]
    for key in REQUIRED:
        ev, gv = exp[key], data[key]
        if isinstance(ev, bool) or isinstance(gv, bool):
            if type(ev) is not type(gv) or ev != gv:
                errors.append(f"FAIL: {key} mismatch.")
        elif isinstance(ev, (int, float)):
            if not isinstance(gv, (int, float)) or isinstance(gv, bool):
                errors.append(f"FAIL: {key} wrong type.")
            elif abs(float(gv) - float(ev)) > 1e-9:
                errors.append(f"FAIL: {key} value mismatch.")
        elif ev != gv:
            errors.append(f"FAIL: {key} mismatch.")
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
