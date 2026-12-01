#!/usr/bin/env python3
"""Two-layer checker for s0498."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TYPES = {"earth_curvature", "atmospheric", "traverse_closure", "azimuth", "level_run", "marker_placement"}
UNITS = {"m", "ft", "deg"}


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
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
    if set(obj.keys()) != {"correction_type", "value", "unit"}:
        fixes.append("FIX: Object must have exactly the keys correction_type, value, unit.")
    if obj.get("correction_type") not in TYPES:
        fixes.append("FIX: correction_type must be one of the allowed types.")
    v = obj.get("value")
    if not (isinstance(v, (int, float)) and not isinstance(v, bool)):
        fixes.append("FIX: value must be a JSON number.")
    if obj.get("unit") not in UNITS:
        fixes.append("FIX: unit must be m, ft, or deg.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if obj["correction_type"] != exp["correction_type"]:
        errors.append("FAIL: correction_type mismatch.")
    if type(obj["value"]) is not type(exp["value"]) and not (
        isinstance(obj["value"], (int, float)) and isinstance(exp["value"], (int, float))
    ):
        errors.append("FAIL: value has wrong type.")
    tol = 0.0005
    if not math.isclose(float(obj["value"]), float(exp["value"]), abs_tol=tol):
        errors.append("FAIL: value outside tolerance.")
    if obj["unit"] != exp["unit"]:
        errors.append("FAIL: unit mismatch.")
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
