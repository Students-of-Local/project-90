#!/usr/bin/env python3
"""Two-layer checker for s1370 welding settings."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

NUMERIC = ["thickness_mm", "amperage_a", "voltage_v", "wire_feed_m_min", "travel_speed_mm_s", "gas_flow_l_min"]
STRINGS = ["job_id", "process", "base_metal"]
PROCESSES = {"MIG", "TIG", "STICK", "FLUX_CORE", "SOLDER", "BRAZE"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if obj is None:
        return errs
    fixes: list[str] = []
    for k in STRINGS + NUMERIC:
        if k not in obj:
            fixes.append(f"FIX: Missing field {k}.")
    if obj.get("process") not in PROCESSES:
        fixes.append("FIX: process must be one of MIG, TIG, STICK, FLUX_CORE, SOLDER, BRAZE.")
    for k in NUMERIC:
        v = obj.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            fixes.append(f"FIX: {k} must be a JSON number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errs = check_runtime(case["input"], output)
    if errs:
        return errs
    obj = json.loads(output)
    exp = case["expected"]
    for k in STRINGS + ["process"]:
        if obj.get(k) != exp.get(k):
            errs.append(f"FAIL: {k} mismatch.")
    for k in NUMERIC:
        if not isinstance(exp.get(k), (int, float)):
            continue
        tol = 0.05 if k in ("amperage_a", "travel_speed_mm_s") else 1e-6
        if abs(float(obj[k]) - float(exp[k])) > tol:
            errs.append(f"FAIL: {k} mismatch.")
    extra = set(obj) - set(STRINGS) - set(NUMERIC)
    if extra:
        errs.append("FAIL: unexpected keys.")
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
