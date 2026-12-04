#!/usr/bin/env python3
"""Two-layer checker for s0076."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["site_name", "applicant", "permit_type", "total_fee_usd", "area_sqft", "submission_status"]
PERMITS = {"demolition", "cleanup", "remediation", "construction"}
STATUSES = {"ready_to_submit", "incomplete"}


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    for k in REQUIRED:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    extra = set(obj) - set(REQUIRED)
    if extra:
        fixes.append(f"FIX: Remove extra keys {sorted(extra)}.")
    if obj.get("permit_type") not in PERMITS:
        fixes.append("FIX: permit_type must be demolition, cleanup, remediation or construction.")
    if obj.get("submission_status") not in STATUSES:
        fixes.append("FIX: submission_status must be ready_to_submit or incomplete.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for k in REQUIRED:
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if ev is not ov:
                errors.append(f"FAIL: {k} wrong type or value.")
        elif isinstance(ev, (int, float)):
            if not isinstance(ov, (int, float)) or isinstance(ov, bool):
                errors.append(f"FAIL: {k} must be a number.")
            elif abs(float(ov) - float(ev)) > 1e-6 * max(1.0, abs(float(ev))):
                errors.append(f"FAIL: {k} expected {ev}, got {ov}.")
        else:
            if ov != ev:
                errors.append(f"FAIL: {k} expected {ev!r}, got {ov!r}.")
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
