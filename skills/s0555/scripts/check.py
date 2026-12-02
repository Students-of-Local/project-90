#!/usr/bin/env python3
"""Two-layer checker for s0555."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

DATUMS = {"WGS84", "NAD83"}
SOURCES = {"gps_fix", "remote_sensing", "averaged"}
KEYS = ["plot_id", "latitude", "longitude", "datum", "source"]


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc}). Return only the JSON object."


def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != set(KEYS):
        fixes.append(f"FIX: Keys must be exactly {KEYS}.")
    if not isinstance(obj.get("plot_id"), str):
        fixes.append("FIX: plot_id must be a string.")
    for k in ("latitude", "longitude"):
        if not _is_num(obj.get(k)):
            fixes.append(f"FIX: {k} must be a finite number (decimal degrees).")
    if obj.get("datum") not in DATUMS:
        fixes.append("FIX: datum must be WGS84 or NAD83.")
    if obj.get("source") not in SOURCES:
        fixes.append("FIX: source must be gps_fix, remote_sensing, or averaged.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if type(obj["plot_id"]) is not type(exp["plot_id"]) or obj["plot_id"] != exp["plot_id"]:
        errors.append("FAIL: plot_id differs from expected.")
    for k in ("latitude", "longitude"):
        tol = 0.0000005
        if type(obj[k]) is not type(exp[k]) and not (_is_num(obj[k]) and _is_num(exp[k])):
            errors.append(f"FAIL: {k} wrong type.")
        elif abs(float(obj[k]) - float(exp[k])) > tol:
            errors.append(f"FAIL: {k} differs from expected.")
    for k in ("datum", "source"):
        if type(obj[k]) is not type(exp[k]) or obj[k] != exp[k]:
            errors.append(f"FAIL: {k} differs from expected.")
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
