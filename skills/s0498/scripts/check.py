#!/usr/bin/env python3
"""Two-layer checker for s0498."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = [
    "project_name",
    "earth_curvature_correction_m",
    "atmospheric_refraction_correction_m",
    "traverse_linear_misclosure_m",
    "traverse_within_tolerance",
    "azimuths_deg",
    "level_run_misclosure_m",
    "level_run_within_tolerance",
    "marker_offset_residuals_m",
]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    fixes = []
    extra = set(obj) - set(KEYS)
    missing = set(KEYS) - set(obj)
    if extra:
        fixes.append(f"FIX: Remove unexpected keys: {sorted(extra)}.")
    if missing:
        fixes.append(f"FIX: Add missing keys: {sorted(missing)}.")
    return obj, fixes


def _num_ok(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if not isinstance(obj.get("project_name"), str):
        fixes.append("FIX: project_name must be a string.")
    for k in ("earth_curvature_correction_m", "atmospheric_refraction_correction_m",
              "traverse_linear_misclosure_m", "level_run_misclosure_m"):
        if k in obj and not _num_ok(obj[k]):
            fixes.append(f"FIX: {k} must be a finite number.")
    for k in ("traverse_within_tolerance", "level_run_within_tolerance"):
        if k in obj and not isinstance(obj[k], bool):
            fixes.append(f"FIX: {k} must be true or false.")
    for k in ("azimuths_deg", "marker_offset_residuals_m"):
        if k in obj and not isinstance(obj[k], list):
            fixes.append(f"FIX: {k} must be an array.")
    return fixes


def _close(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, str) or isinstance(b, str):
        return type(a) is type(b) and a == b
    if isinstance(a, list) or isinstance(b, list):
        return (isinstance(a, list) and isinstance(b, list) and len(a) == len(b)
                and all(_close(x, y) for x, y in zip(a, b)))
    if _num_ok(a) and _num_ok(b):
        return abs(a - b) <= 1e-6
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        if not _close(obj.get(k), exp.get(k)):
            errors.append(f"FAIL: {k} expected {exp.get(k)!r} got {obj.get(k)!r}")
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
