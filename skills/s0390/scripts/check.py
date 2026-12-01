#!/usr/bin/env python3
"""Two-layer checker for s0390."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

MATERIALS = {"steel", "aluminum", "brass", "plastic", "titanium"}
KEYS = ["part_number", "material", "length_mm", "tolerance_mm"]


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as e:
        return None, f"FIX: Output is not valid JSON ({e})."


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    extra = set(obj) - set(KEYS)
    missing = set(KEYS) - set(obj)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    if missing:
        fixes.append(f"FIX: Add missing keys: {sorted(missing)}.")
    if isinstance(obj.get("part_number"), str) is False and "part_number" in obj:
        fixes.append("FIX: part_number must be a string.")
    if obj.get("material") not in MATERIALS and "material" in obj:
        fixes.append("FIX: material must be one of steel, aluminum, brass, plastic, titanium.")
    for k in ("length_mm", "tolerance_mm"):
        if k in obj and not _is_num(obj[k]):
            fixes.append(f"FIX: {k} must be a JSON number, not a string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if obj["part_number"] != exp["part_number"]:
        errors.append("FAIL: part_number mismatch.")
    if obj["material"] != exp["material"]:
        errors.append("FAIL: material mismatch.")
    for k in ("length_mm", "tolerance_mm"):
        tol = 0.0005 if k == "tolerance_mm" else 0.05
        if abs(float(obj[k]) - float(exp[k])) > min(tol, 0.01):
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
