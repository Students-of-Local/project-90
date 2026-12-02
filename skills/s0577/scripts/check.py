#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ["station_id", "parameter", "period_start", "period_end", "unit", "record_count", "mean_value", "recipient_category"]
PARAMS = {"stage", "discharge", "precipitation", "water_temperature"}
UNITS = {"ft", "cfs", "in", "degC"}
CATS = {"contractor", "government", "public"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str) -> Any:
    try:
        return json.loads(output.strip())
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object with no fences or prose."]
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the eight specified keys.")
    if obj.get("parameter") not in PARAMS:
        fixes.append("FIX: parameter must be one of stage, discharge, precipitation, water_temperature.")
    if obj.get("unit") not in UNITS:
        fixes.append("FIX: unit must be one of ft, cfs, in, degC.")
    if obj.get("recipient_category") not in CATS:
        fixes.append("FIX: recipient_category must be one of contractor, government, public.")
    for k in ("period_start", "period_end"):
        v = obj.get(k)
        if not isinstance(v, str) or not DATE_RE.match(v):
            fixes.append(f"FIX: {k} must be YYYY-MM-DD.")
    rc = obj.get("record_count")
    if type(rc) is not int or rc < 0:
        fixes.append("FIX: record_count must be a non-negative integer.")
    mv = obj.get("mean_value")
    if type(mv) not in (int, float):
        fixes.append("FIX: mean_value must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = _parse(output)
    for k in KEYS:
        if k not in exp:
            continue
        ev, ov = exp[k], obj.get(k)
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} has wrong type.")
        elif isinstance(ev, float):
            tol = 0.005
            if abs(ev - ov) > tol:
                errors.append(f"FAIL: {k} differs.")
        elif ev != ov:
            errors.append(f"FAIL: {k} differs.")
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
