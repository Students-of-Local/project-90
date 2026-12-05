#!/usr/bin/env python3
"""Deterministic two-layer checker for s1370."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = [
    "job_number", "part_name", "process", "current_a", "voltage_v",
    "wire_feed_m_per_min", "travel_speed_mm_per_min", "gas_flow_l_per_min",
    "heat_input_kj_per_mm",
]
NUMERIC = ["current_a", "voltage_v", "wire_feed_m_per_min", "travel_speed_mm_per_min",
           "gas_flow_l_per_min", "heat_input_kj_per_mm"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Unexpected key {k}.")
    for k in NUMERIC:
        v = obj.get(k)
        if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))):
            fixes.append(f"FIX: {k} must be a number.")
    if obj.get("process") not in ("mig", "tig", "stick"):
        fixes.append("FIX: process must be one of mig, tig, stick.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        if k not in exp:
            continue
        ev = exp[k]
        ov = obj.get(k)
        if k in NUMERIC:
            if isinstance(ev, bool) or not isinstance(ov, (int, float)) or isinstance(ov, bool):
                errors.append(f"FAIL: {k} type mismatch.")
                continue
            tol = 0.05
            if not math.isfinite(float(ov)) or abs(float(ov) - float(ev)) > tol:
                errors.append(f"FAIL: {k} expected {ev}, got {ov}.")
        else:
            if type(ov) is not type(ev) or ov != ev:
                errors.append(f"FAIL: {k} expected {ev!r}, got {ov!r}.")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case.get("input"), output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
