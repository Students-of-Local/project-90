#!/usr/bin/env python3
"""Two-layer checker for s0369."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

INDICATORS = {"detection_rate", "mean_time_to_respond_hours", "patch_compliance_percent", "failed_login_rate_percent"}
ASSESSMENTS = {"effective", "needs_improvement", "ineffective"}
KEYS = ["control", "indicator", "measured_value", "target_value", "meets_target", "assessment"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output the JSON object only."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _shape(obj: dict) -> list[str]:
    fixes = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Use exactly these keys: " + ", ".join(KEYS) + ".")
    if obj.get("indicator") not in INDICATORS:
        fixes.append("FIX: indicator must be one of the allowed indicator names.")
    if obj.get("assessment") not in ASSESSMENTS:
        fixes.append("FIX: assessment must be effective, needs_improvement, or ineffective.")
    for k in ("measured_value", "target_value"):
        v = obj.get(k)
        if type(v) not in (int, float) or not math.isfinite(v):
            fixes.append(f"FIX: {k} must be a finite JSON number.")
    if type(obj.get("meets_target")) is not bool:
        fixes.append("FIX: meets_target must be JSON true or false.")
    if not isinstance(obj.get("control"), str):
        fixes.append("FIX: control must be a JSON string.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    return _shape(obj)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} has wrong JSON type.")
        elif isinstance(ev, float):
            tol = 0.5 * 10 ** (-len(repr(ev).split(".")[1])) if "." in repr(ev) else 0.0
            if abs(ev - ov) > max(tol, 1e-9):
                errors.append(f"FAIL: {k} differs from expected.")
        elif ev != ov:
            errors.append(f"FAIL: {k} differs from expected.")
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
