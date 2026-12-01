#!/usr/bin/env python3
"""Two-layer checker for s0555."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output), None
    except (json.JSONDecodeError, ValueError) as exc:
        return None, f"FIX: Output is not valid JSON ({exc}). Return only the JSON object."


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: Top-level value must be a JSON object."]
    if set(data.keys()) != {"points", "datum"}:
        fixes.append("FIX: Top-level keys must be exactly 'points' and 'datum'.")
    if data.get("datum") != "WGS84":
        fixes.append("FIX: datum must be the string \"WGS84\".")
    pts = data.get("points")
    if not isinstance(pts, list):
        fixes.append("FIX: 'points' must be an array.")
        return fixes
    for i, p in enumerate(pts):
        if not isinstance(p, dict) or set(p.keys()) != {"label", "latitude", "longitude", "source"}:
            fixes.append(f"FIX: points[{i}] must have exactly label, latitude, longitude, source.")
            continue
        if not isinstance(p["label"], str):
            fixes.append(f"FIX: points[{i}].label must be a string.")
        if not _is_num(p["latitude"]) or not _is_num(p["longitude"]):
            fixes.append(f"FIX: points[{i}] latitude and longitude must be JSON numbers.")
        elif not (-90 <= p["latitude"] <= 90 and -180 <= p["longitude"] <= 180):
            fixes.append(f"FIX: points[{i}] coordinates out of range.")
        if p["source"] not in ("gps", "remote_sensing"):
            fixes.append(f"FIX: points[{i}].source must be \"gps\" or \"remote_sensing\".")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    exp = case["expected"]
    if data.get("datum") != exp["datum"]:
        errors.append("FAIL: datum mismatch.")
    if len(data["points"]) != len(exp["points"]):
        errors.append("FAIL: wrong number of points.")
        return errors
    for i, (got, want) in enumerate(zip(data["points"], exp["points"])):
        if got["label"] != want["label"]:
            errors.append(f"FAIL: points[{i}].label mismatch.")
        if got["source"] != want["source"]:
            errors.append(f"FAIL: points[{i}].source mismatch.")
        for k in ("latitude", "longitude"):
            tol = 5e-7
            if not math.isclose(float(got[k]), float(want[k]), abs_tol=tol):
                errors.append(f"FAIL: points[{i}].{k} mismatch.")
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
