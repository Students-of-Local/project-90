#!/usr/bin/env python3
"""Two-layer checker for s0555 (spatial coordinate identification)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

DATUMS = {"WGS84", "NAD83", "ETRS89", "OTHER"}
FIXES = {"rtk_fixed", "dgps", "autonomous", "float", "unknown"}
KEYS = ["point_id", "latitude", "longitude", "datum", "fix_quality", "altitude_m"]


def _parse(output: str) -> tuple[Any, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; return only the JSON object."]
    try:
        return json.loads(text), []
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    fixes: list[str] = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys point_id, latitude, longitude, datum, fix_quality, altitude_m.")
    if not isinstance(obj.get("point_id"), str):
        fixes.append("FIX: point_id must be a string.")
    for k in ("latitude", "longitude", "altitude_m"):
        if not _is_num(obj.get(k)):
            fixes.append(f"FIX: {k} must be a JSON number.")
    if _is_num(obj.get("latitude")) and not -90 <= obj["latitude"] <= 90:
        fixes.append("FIX: latitude must be between -90 and 90.")
    if _is_num(obj.get("longitude")) and not -180 <= obj["longitude"] <= 180:
        fixes.append("FIX: longitude must be between -180 and 180.")
    if obj.get("datum") not in DATUMS:
        fixes.append("FIX: datum must be one of WGS84, NAD83, ETRS89, OTHER.")
    if obj.get("fix_quality") not in FIXES:
        fixes.append("FIX: fix_quality must be one of rtk_fixed, dgps, autonomous, float, unknown.")
    return fixes


def _same_num(a: Any, b: Any, tol: float = 1e-6) -> bool:
    if type(a) is not type(b) and not (_is_num(a) and _is_num(b)):
        return False
    if not (_is_num(a) and _is_num(b)):
        return False
    return math.isclose(float(a), float(b), rel_tol=0, abs_tol=tol)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if obj.get("point_id") != exp["point_id"]:
        errors.append("FAIL: point_id differs from expected.")
    if not _same_num(obj.get("latitude"), exp["latitude"]):
        errors.append("FAIL: latitude differs from expected.")
    if not _same_num(obj.get("longitude"), exp["longitude"]):
        errors.append("FAIL: longitude differs from expected.")
    if obj.get("datum") != exp["datum"]:
        errors.append("FAIL: datum differs from expected.")
    if obj.get("fix_quality") != exp["fix_quality"]:
        errors.append("FAIL: fix_quality differs from expected.")
    if not _same_num(obj.get("altitude_m"), exp["altitude_m"]):
        errors.append("FAIL: altitude_m differs from expected.")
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
