#!/usr/bin/env python3
"""Deterministic checker for s0430 PV simulation output."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["system_name", "annual_ac_energy_kwh", "performance_ratio", "specific_yield_kwh_per_kwp", "optimization_note"]
NOTES = {"loss-dominant-soiling", "loss-dominant-temperature", "loss-dominant-wiring", "no-dominant-loss"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    fixes = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly these keys: " + ", ".join(KEYS) + ".")
    return obj, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if not isinstance(obj.get("system_name"), str):
        fixes.append("FIX: system_name must be a string.")
    for k in ("annual_ac_energy_kwh", "performance_ratio", "specific_yield_kwh_per_kwp"):
        v = obj.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            fixes.append(f"FIX: {k} must be a number.")
    if obj.get("optimization_note") not in NOTES:
        fixes.append("FIX: optimization_note must be one of the allowed labels.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if isinstance(ev, str):
            if type(ov) is not str or ov != ev:
                errors.append(f"FAIL: {k} mismatch.")
        else:
            if isinstance(ov, bool) or not isinstance(ov, (int, float)):
                errors.append(f"FAIL: {k} type.")
            elif abs(float(ov) - float(ev)) > 0.05 * max(1.0, abs(float(ev))) * 1e-3 + 1e-9:
                errors.append(f"FAIL: {k} value.")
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
