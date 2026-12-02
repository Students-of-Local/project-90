#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

ALLOWED_COMP = {"curvature_correction", "atmospheric_correction", "traverse_closure", "azimuth", "level_run", "marker_placement"}
ALLOWED_UNIT = {"m", "ft", "deg"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception:
        return None, ["FIX: Output must be a single JSON object with no extra text."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    fixes = []
    if set(obj.keys()) != {"computation", "value", "unit"}:
        fixes.append("FIX: Use exactly the keys computation, value, unit.")
    if obj.get("computation") not in ALLOWED_COMP:
        fixes.append("FIX: computation must be one of the allowed names.")
    v = obj.get("value")
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
        fixes.append("FIX: value must be a finite JSON number.")
    if obj.get("unit") not in ALLOWED_UNIT:
        fixes.append("FIX: unit must be m, ft, or deg.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj["computation"]) is not str or obj["computation"] != exp["computation"]:
        errors.append("FAIL: computation differs from expected.")
    if type(obj["unit"]) is not str or obj["unit"] != exp["unit"]:
        errors.append("FAIL: unit differs from expected.")
    tol = 0.00005
    if type(obj["value"]) not in (int, float) or abs(float(obj["value"]) - float(exp["value"])) > tol:
        errors.append("FAIL: value differs from expected beyond tolerance.")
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
