#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ENUM_CHANGE_TYPE = {"coverage_increase", "coverage_decrease", "address_correction", "vehicle_or_property_update", "none"}
ENUM_EFFECT = {"broadened", "narrowed", "unchanged"}
ENUM_YESNO = {"yes", "no"}


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object."]
    keys = {"change_needed", "change_type", "premium_change_usd", "new_annual_premium_usd", "effective_date", "coverage_effect"}
    if set(obj) != keys:
        fixes.append("FIX: Use exactly the six required keys.")
    if obj.get("change_needed") not in ENUM_YESNO:
        fixes.append("FIX: change_needed must be yes or no.")
    if obj.get("change_type") not in ENUM_CHANGE_TYPE:
        fixes.append("FIX: change_type is not an allowed value.")
    if obj.get("coverage_effect") not in ENUM_EFFECT:
        fixes.append("FIX: coverage_effect is not an allowed value.")
    for k in ("premium_change_usd", "new_annual_premium_usd"):
        if not _is_num(obj.get(k)):
            fixes.append(f"FIX: {k} must be a number.")
    if not isinstance(obj.get("effective_date"), str):
        fixes.append("FIX: effective_date must be a YYYY-MM-DD string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = _parse(output)
    for k, v in exp.items():
        got = obj.get(k)
        if isinstance(v, bool) or isinstance(got, bool):
            if got is not v:
                errors.append(f"FAIL: {k} mismatch.")
        elif _is_num(v):
            if not _is_num(got) or abs(got - v) > 1e-6:
                errors.append(f"FAIL: {k} mismatch.")
        elif got != v:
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
