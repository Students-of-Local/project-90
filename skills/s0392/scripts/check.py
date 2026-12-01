#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED_MATERIALS = {"concrete", "steel", "timber", "masonry"}
ALLOWED_UNITS = {"m3", "kg", "m2"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown code fences; output a bare JSON object."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Top-level value must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for key in ("structure", "dimensions", "materials"):
        if key not in obj:
            fixes.append(f"FIX: Missing key '{key}'.")
    dims = obj.get("dimensions")
    if isinstance(dims, dict):
        for k in ("length_m", "width_m", "height_m"):
            v = dims.get(k)
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                fixes.append(f"FIX: dimensions.{k} must be a number.")
    mats = obj.get("materials")
    if isinstance(mats, list):
        for m in mats:
            if not isinstance(m, dict):
                fixes.append("FIX: Each materials entry must be an object.")
                continue
            if m.get("material") not in ALLOWED_MATERIALS:
                fixes.append("FIX: material must be one of concrete, steel, timber, masonry.")
            if m.get("unit") not in ALLOWED_UNITS:
                fixes.append("FIX: unit must be one of m3, kg, m2.")
    return fixes


def _same_number(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) < 0.005


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj.get("structure") != exp["structure"]:
        errors.append("FAIL: structure differs from expected.")
    for k in ("length_m", "width_m", "height_m"):
        if not _same_number(obj["dimensions"].get(k), exp["dimensions"][k]):
            errors.append(f"FAIL: dimensions.{k} differs from expected.")
    if len(obj["materials"]) != len(exp["materials"]):
        errors.append("FAIL: materials count differs from expected.")
    else:
        for got, want in zip(obj["materials"], exp["materials"]):
            if got.get("material") != want["material"]:
                errors.append("FAIL: material differs from expected.")
            if got.get("unit") != want["unit"]:
                errors.append("FAIL: unit differs from expected.")
            if not _same_number(got.get("quantity"), want["quantity"]):
                errors.append("FAIL: quantity differs from expected.")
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
