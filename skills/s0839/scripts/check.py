#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = ["plan_id", "device_type", "selected_device_setting", "sized_dimension_cm", "safety_status", "efficacy_status"]
DEVICES = {"compensator", "shield", "wedge"}
SAFETY = {"within_limit", "exceeds_limit"}
EFFICACY = {"adequate", "inadequate"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must contain exactly the keys: " + ", ".join(KEYS) + ".")
    if obj.get("device_type") not in DEVICES:
        fixes.append("FIX: device_type must be compensator, shield, or wedge.")
    if obj.get("safety_status") not in SAFETY:
        fixes.append("FIX: safety_status must be within_limit or exceeds_limit.")
    if obj.get("efficacy_status") not in EFFICACY:
        fixes.append("FIX: efficacy_status must be adequate or inadequate.")
    for k in ("selected_device_setting", "sized_dimension_cm"):
        v = obj.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            fixes.append(f"FIX: {k} must be a finite number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        ev = exp[k]
        gv = obj[k]
        if isinstance(ev, bool) or isinstance(gv, bool):
            if type(ev) is not type(gv) or ev != gv:
                errors.append(f"FAIL: {k} mismatch.")
        elif isinstance(ev, (int, float)):
            if not isinstance(gv, (int, float)) or abs(gv - ev) > 1e-9:
                errors.append(f"FAIL: {k} mismatch.")
        elif gv != ev:
            errors.append(f"FAIL: {k} mismatch.")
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
