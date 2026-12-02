#!/usr/bin/env python3
"""Two-layer checker for skill s0981."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = ["property_name", "parcel_id", "compliance_status", "margin"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output raw JSON only."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if set(obj.keys()) != set(REQUIRED_KEYS):
        fixes.append("FIX: Output must have exactly the keys property_name, parcel_id, compliance_status, margin.")
    if obj.get("compliance_status") not in ("met", "not_met"):
        fixes.append("FIX: compliance_status must be \"met\" or \"not_met\".")
    m = obj.get("margin")
    if not (isinstance(m, (int, float)) and not isinstance(m, bool)):
        fixes.append("FIX: margin must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for key in REQUIRED_KEYS:
        ev, ov = exp[key], obj[key]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if ev is not ov:
                errors.append(f"FAIL: {key} mismatch.")
        elif isinstance(ev, (int, float)):
            if not isinstance(ov, (int, float)) or abs(float(ov) - float(ev)) > 1e-9:
                errors.append(f"FAIL: {key} mismatch.")
        else:
            if type(ov) is not type(ev) or ov != ev:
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
