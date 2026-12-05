#!/usr/bin/env python3
"""Checker for the s0577 hydrologic data delivery lookup skill."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ["requester", "request_type", "station", "period_start", "period_end", "record_count", "total_volume"]
TYPES_ENUM = {"streamflow", "precipitation", "water_quality"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str):
    try:
        return json.loads(output.strip())
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        fixes.append("FIX: Output is empty.")
        return fixes
    obj = _parse(output)
    if not isinstance(obj, dict):
        fixes.append("FIX: Output must be a single JSON object.")
        return fixes
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Output must have exactly the keys " + ", ".join(KEYS) + " in that order.")
    if obj.get("request_type") not in TYPES_ENUM:
        fixes.append("FIX: request_type must be streamflow, precipitation, or water_quality.")
    for k in ("period_start", "period_end"):
        v = obj.get(k)
        if not isinstance(v, str) or not DATE_RE.match(v):
            fixes.append(f"FIX: {k} must be a YYYY-MM-DD date string.")
    rc = obj.get("record_count")
    if type(rc) is not int:
        fixes.append("FIX: record_count must be an integer.")
    tv = obj.get("total_volume")
    if not (type(tv) in (int, float) and math.isfinite(tv)):
        fixes.append("FIX: total_volume must be a finite number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        if k not in exp:
            continue
        ev, ov = exp[k], obj.get(k)
        if k == "record_count":
            if type(ov) is not int or ov != ev:
                errors.append(f"FAIL: record_count expected {ev!r}, got {ov!r}.")
        elif k == "total_volume":
            if type(ov) not in (int, float) or not math.isclose(float(ov), float(ev), rel_tol=0, abs_tol=1e-6):
                errors.append(f"FAIL: total_volume expected {ev!r}, got {ov!r}.")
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
