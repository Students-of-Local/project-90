#!/usr/bin/env python3
"""Deterministic two-layer checker for s0823."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["patient", "eye", "sphere", "cylinder", "axis"]
TOL = 0.005


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output must be one JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    fixes = []
    for k in REQUIRED:
        if k not in obj:
            fixes.append(f"FIX: Missing key `{k}`.")
    extra = set(obj) - set(REQUIRED)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    return obj, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if obj.get("eye") not in ("OD", "OS"):
        fixes.append("FIX: eye must be OD or OS.")
    if not isinstance(obj.get("axis"), int) or isinstance(obj.get("axis"), bool):
        fixes.append("FIX: axis must be an integer.")
    elif not 0 <= obj["axis"] <= 180:
        fixes.append("FIX: axis must be 0-180.")
    for k in ("sphere", "cylinder"):
        v = obj.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            fixes.append(f"FIX: {k} must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj["patient"] != exp["patient"]:
        errors.append("FAIL: patient differs.")
    if obj["eye"] != exp["eye"]:
        errors.append("FAIL: eye differs.")
    for k in ("sphere", "cylinder"):
        if abs(float(obj[k]) - float(exp[k])) > TOL:
            errors.append(f"FAIL: {k} differs.")
    if type(obj["axis"]) is not int or obj["axis"] != exp["axis"]:
        errors.append("FAIL: axis differs.")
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
