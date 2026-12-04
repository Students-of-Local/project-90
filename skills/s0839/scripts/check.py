#!/usr/bin/env python3
"""Checker for s0839: beam modifier device plan."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VALID_DEVICES = {"compensator", "shield", "wedge_filter", "none"}


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    try:
        data = json.loads(output)
    except Exception:
        return ["FIX: Output must be a single JSON object."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    devices = data.get("devices")
    if not isinstance(devices, list) or not devices:
        fixes.append("FIX: 'devices' must be a non-empty list.")
    else:
        for d in devices:
            if d not in VALID_DEVICES:
                fixes.append(f"FIX: device '{d}' is not one of compensator, shield, wedge_filter, none.")
    if data.get("shielding_required") not in ("yes", "no"):
        fixes.append("FIX: 'shielding_required' must be 'yes' or 'no'.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    data = json.loads(output)
    if type(data.get("treatment_site")) is not str or data["treatment_site"] != exp["treatment_site"]:
        errors.append("FAIL: treatment_site mismatch.")
    if sorted(data["devices"]) != sorted(exp["devices"]):
        errors.append("FAIL: devices mismatch.")
    if data["shielding_required"] != exp["shielding_required"]:
        errors.append("FAIL: shielding_required mismatch.")
    if type(data.get("organ_at_risk")) is not str or data["organ_at_risk"] != exp["organ_at_risk"]:
        errors.append("FAIL: organ_at_risk mismatch.")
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
