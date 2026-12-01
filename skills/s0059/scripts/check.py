#!/usr/bin/env python3
"""Two-layer checker for s0059.

Layer 1 (check_runtime): sees only the input and the output.
Layer 2 (check_grade): adds comparison against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["area", "metric", "status", "value", "unit"]
METRICS = {"use", "demand", "quality"}
STATUSES = {"normal", "elevated", "critical"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be exactly one JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for key in REQUIRED:
        if key not in obj:
            fixes.append(f"FIX: Missing key \"{key}\".")
    extra = set(obj) - set(REQUIRED)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    if "metric" in obj and obj["metric"] not in METRICS:
        fixes.append("FIX: metric must be one of use, demand, quality.")
    if "status" in obj and obj["status"] not in STATUSES:
        fixes.append("FIX: status must be one of normal, elevated, critical.")
    if "value" in obj and (type(obj["value"]) not in (int, float)):
        fixes.append("FIX: value must be a JSON number, not a string or boolean.")
    for key in ("area", "unit"):
        if key in obj and not (isinstance(obj[key], str) and obj[key].strip()):
            fixes.append(f"FIX: {key} must be a non-empty string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for key in REQUIRED:
        ev, ov = exp[key], obj[key]
        if key == "value":
            if type(ov) not in (int, float) or not math.isclose(float(ov), float(ev), rel_tol=0, abs_tol=1e-9):
                errors.append(f"FAIL: value expected {ev}, got {ov!r}.")
        else:
            if type(ov) is not type(ev):
                errors.append(f"FAIL: {key} wrong JSON type.")
            elif ov.strip() != ev.strip() if key in ("area", "unit") else ov != ev:
                errors.append(f"FAIL: {key} expected {ev!r}, got {ov!r}.")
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
