#!/usr/bin/env python3
"""Checker for s0874: psychiatric patient record entry."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KEYS = [
    "patient_name", "unit", "temperature_c", "pulse_bpm", "systolic_mmhg",
    "diastolic_mmhg", "respirations_per_min", "meals_taken", "meals_scheduled",
    "intake", "behavior", "agitation_episodes", "goal_status",
    "medication_given", "doses_given", "doses_ordered",
    "discharge_plan_status", "target_discharge_date",
]
INTS = {"pulse_bpm", "systolic_mmhg", "diastolic_mmhg", "respirations_per_min",
        "meals_taken", "meals_scheduled", "agitation_episodes", "doses_given", "doses_ordered"}
NUMS = {"temperature_c"}
STRS = {"patient_name", "unit", "intake", "behavior", "goal_status",
        "medication_given", "discharge_plan_status", "target_discharge_date"}
ENUMS = {
    "intake": {"full", "partial", "refused"},
    "behavior": {"calm", "restless", "agitated", "withdrawn"},
    "goal_status": {"met", "partially met", "not met"},
    "discharge_plan_status": {"not started", "in progress", "ready"},
}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output.strip())
    except Exception as exc:
        return None, [f"FIX: Output is not valid JSON ({exc})."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append(f"FIX: Missing keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove extra keys: {', '.join(extra)}.")
    for k in INTS:
        if k in obj and (not isinstance(obj[k], int) or isinstance(obj[k], bool)):
            fixes.append(f"FIX: {k} must be an integer, not a string or decimal.")
    for k in NUMS:
        if k in obj and (not isinstance(obj[k], (int, float)) or isinstance(obj[k], bool)):
            fixes.append(f"FIX: {k} must be a number.")
    for k in STRS:
        if k in obj and not isinstance(obj[k], str):
            fixes.append(f"FIX: {k} must be a string.")
    for k, allowed in ENUMS.items():
        if k in obj and obj[k] not in allowed:
            fixes.append(f"FIX: {k} must be one of {sorted(allowed)}.")
    if isinstance(obj.get("target_discharge_date"), str) and not DATE_RE.match(obj["target_discharge_date"]):
        fixes.append("FIX: target_discharge_date must be YYYY-MM-DD.")
    return fixes


def _same(a: Any, b: Any, key: str) -> bool:
    if key in NUMS:
        if not isinstance(a, (int, float)) or isinstance(a, bool):
            return False
        return abs(float(a) - float(b)) < 0.05
    if key in INTS:
        return isinstance(a, int) and not isinstance(a, bool) and a == b
    return type(a) is type(b) and a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        if not _same(obj[k], exp[k], k):
            errors.append(f"FAIL: {k} expected {exp[k]!r}, got {obj[k]!r}.")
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
