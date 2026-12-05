#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TOL = 1e-6


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg}). Return one JSON object only."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    data, errs = _parse(output)
    if errs:
        return errs
    if not isinstance(data, dict) or set(data.keys()) != {"points"}:
        return ["FIX: Top level must be an object with exactly the key `points`."]
    if not isinstance(data["points"], list):
        return ["FIX: `points` must be an array."]
    fixes: list[str] = []
    for i, p in enumerate(data["points"]):
        if not isinstance(p, dict) or set(p.keys()) != {"point_id", "latitude", "longitude", "datum", "scene_id"}:
            fixes.append(f"FIX: points[{i}] must have exactly point_id, latitude, longitude, datum, scene_id.")
            continue
        for k in ("latitude", "longitude"):
            v = p[k]
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                fixes.append(f"FIX: points[{i}].{k} must be a finite JSON number.")
        if p["datum"] not in ("WGS84", "NAD83"):
            fixes.append(f"FIX: points[{i}].datum must be WGS84 or NAD83.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    exp = case["expected"]
    if len(data["points"]) != len(exp["points"]):
        return ["FAIL: wrong number of points."]
    for i, (got, want) in enumerate(zip(data["points"], exp["points"])):
        for k in ("point_id", "datum", "scene_id"):
            if type(got[k]) is not str or got[k] != want[k]:
                errors.append(f"FAIL: points[{i}].{k} expected {want[k]!r}, got {got[k]!r}.")
        for k in ("latitude", "longitude"):
            if type(got[k]) not in (int, float) or abs(got[k] - want[k]) > TOL:
                errors.append(f"FAIL: points[{i}].{k} expected {want[k]}, got {got[k]!r}.")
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
