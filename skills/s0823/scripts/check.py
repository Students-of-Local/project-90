#!/usr/bin/env python3
"""Two-layer checker for s0823: refractive correction values."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["eye", "sphere", "cylinder", "axis"]
TOL = 0.01


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys eye, sphere, cylinder, axis.")
    if not isinstance(obj.get("eye"), str):
        fixes.append("FIX: eye must be a string.")
    for k in ("sphere", "cylinder"):
        v = obj.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            fixes.append(f"FIX: {k} must be a number.")
    ax = obj.get("axis")
    if isinstance(ax, bool) or not isinstance(ax, int):
        fixes.append("FIX: axis must be an integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errs = check_runtime(case["input"], output)
    if errs:
        return errs
    obj = json.loads(output)
    exp = case["expected"]
    if obj["eye"] != exp["eye"]:
        errs.append("FAIL: eye differs.")
    for k in ("sphere", "cylinder"):
        if abs(float(obj[k]) - float(exp[k])) > TOL:
            errs.append(f"FAIL: {k} differs.")
    if obj["axis"] != exp["axis"]:
        errs.append("FAIL: axis differs.")
    return errs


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
