#!/usr/bin/env python3
"""Two-layer checker for s0498: survey calculations."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = [
    "project", "curvature_correction_m", "atmospheric_correction_ppm",
    "atmospheric_correction_m", "traverse_misclosure_m", "traverse_closure_ratio",
    "adjusted_azimuths", "level_run_misclosure_m", "level_run_allowable_m",
    "level_run_status", "marker_offsets",
]
NUM_KEYS = [
    "curvature_correction_m", "atmospheric_correction_ppm", "atmospheric_correction_m",
    "traverse_misclosure_m", "traverse_closure_ratio", "level_run_misclosure_m",
    "level_run_allowable_m",
]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output.strip())
    except Exception as e:
        return None, [f"FIX: Output is not valid JSON ({e})."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if obj is None:
        return errs
    fixes: list[str] = []
    missing = [k for k in KEYS if k not in obj]
    if missing:
        fixes.append(f"FIX: Missing keys: {', '.join(missing)}.")
    extra = [k for k in obj if k not in KEYS]
    if extra:
        fixes.append(f"FIX: Remove unexpected keys: {', '.join(extra)}.")
    for k in NUM_KEYS:
        if k in obj and not _is_num(obj[k]):
            fixes.append(f"FIX: {k} must be a finite number.")
    if "level_run_status" in obj and obj["level_run_status"] not in ("within", "exceeds"):
        fixes.append("FIX: level_run_status must be 'within' or 'exceeds'.")
    if not isinstance(obj.get("adjusted_azimuths"), list):
        fixes.append("FIX: adjusted_azimuths must be a list.")
    if not isinstance(obj.get("marker_offsets"), list):
        fixes.append("FIX: marker_offsets must be a list.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if obj.get("project") != exp["project"]:
        errors.append("FAIL: project mismatch.")
    for k in NUM_KEYS:
        e = exp[k]
        tol = max(abs(e) * 1e-4, 1e-6)
        if not _is_num(obj.get(k)) or abs(obj[k] - e) > tol:
            errors.append(f"FAIL: {k} mismatch.")
    if obj.get("level_run_status") != exp["level_run_status"]:
        errors.append("FAIL: level_run_status mismatch.")
    if obj.get("adjusted_azimuths") != exp["adjusted_azimuths"]:
        errors.append("FAIL: adjusted_azimuths mismatch.")
    if obj.get("marker_offsets") != exp["marker_offsets"]:
        errors.append("FAIL: marker_offsets mismatch.")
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
