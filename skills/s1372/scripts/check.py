#!/usr/bin/env python3
"""Checker for the s1372 plating setup skill.

Layer 1 (check_runtime): sees only the input and the candidate output.
Layer 2 (check_grade): adds comparison against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

PROCESSES = {"zinc_plate", "nickel_plate", "chrome_plate", "anodize"}
SUMMARIES = {
    "standard_setup",
    "high_current_setup",
    "long_cycle_setup",
    "high_current_long_cycle_setup",
}
TOP_KEYS = {"schedule_id", "setups"}
SETUP_KEYS = {
    "run_id", "machine", "process", "bath_chemistry", "rack_type",
    "current_amps", "duration_min", "setup_summary",
}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg}). Return one JSON object only."]


def _check_shape(obj: Any) -> list[str]:
    errs: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    if set(obj.keys()) != TOP_KEYS:
        errs.append(f"FIX: Top-level keys must be exactly {sorted(TOP_KEYS)}.")
    if not isinstance(obj.get("schedule_id"), str):
        errs.append("FIX: schedule_id must be a string.")
    setups = obj.get("setups")
    if not isinstance(setups, list):
        errs.append("FIX: setups must be an array.")
        return errs
    for i, s in enumerate(setups):
        if not isinstance(s, dict):
            errs.append(f"FIX: setups[{i}] must be an object.")
            continue
        if set(s.keys()) != SETUP_KEYS:
            errs.append(f"FIX: setups[{i}] keys must be exactly {sorted(SETUP_KEYS)}.")
        for k in ("run_id", "machine", "bath_chemistry", "rack_type"):
            if not isinstance(s.get(k), str):
                errs.append(f"FIX: setups[{i}].{k} must be a string.")
        if s.get("process") not in PROCESSES:
            errs.append(f"FIX: setups[{i}].process must be one of {sorted(PROCESSES)}.")
        if s.get("setup_summary") not in SUMMARIES:
            errs.append(f"FIX: setups[{i}].setup_summary must be one of {sorted(SUMMARIES)}.")
        amps = s.get("current_amps")
        if type(amps) not in (int, float) or isinstance(amps, bool):
            errs.append(f"FIX: setups[{i}].current_amps must be a number, not a string.")
        dur = s.get("duration_min")
        if type(dur) is not int:
            errs.append(f"FIX: setups[{i}].duration_min must be an integer.")
    return errs


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    return _check_shape(obj)


def _same_value(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
            pass
        else:
            return False
    if isinstance(a, float) or isinstance(b, float):
        if not (math.isfinite(float(a)) and math.isfinite(float(b))):
            return False
        tol = max(abs(float(b)) * 1e-9, 1e-9)
        return abs(float(a) - float(b)) <= tol
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if not _same_value(obj["schedule_id"], exp["schedule_id"]):
        errors.append("FAIL: schedule_id differs from expected.")
    if len(obj["setups"]) != len(exp["setups"]):
        errors.append("FAIL: number of setups differs from expected.")
        return errors
    for i, (got, want) in enumerate(zip(obj["setups"], exp["setups"])):
        for key in sorted(SETUP_KEYS):
            if not _same_value(got.get(key), want.get(key)):
                errors.append(f"FAIL: setups[{i}].{key} differs from expected.")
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
