#!/usr/bin/env python3
"""Deterministic two-layer checker for Project 90 skill s1483."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

NUMBER_TOL = 0.049


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validate_output(data: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    req = {"aircraft_registration", "compartments"}
    if set(data) != req:
        fixes.append("FIX: Top-level keys must be exactly aircraft_registration and compartments.")
    if not isinstance(data.get("aircraft_registration"), str):
        fixes.append("FIX: aircraft_registration must be a string.")
    comps = data.get("compartments")
    if not isinstance(comps, list):
        fixes.append("FIX: compartments must be an array.")
    else:
        for i, row in enumerate(comps):
            p = f"compartments[{i}]"
            if not isinstance(row, dict):
                fixes.append(f"FIX: {p} must be an object.")
                continue
            if set(row) != {"compartment_code", "total_load_lb", "max_load_lb", "status"}:
                fixes.append(f"FIX: {p} keys are wrong.")
            if not isinstance(row.get("compartment_code"), str):
                fixes.append(f"FIX: {p}.compartment_code must be a string.")
            if not _is_number(row.get("total_load_lb")):
                fixes.append(f"FIX: {p}.total_load_lb must be a number.")
            if not _is_number(row.get("max_load_lb")):
                fixes.append(f"FIX: {p}.max_load_lb must be a number.")
            if row.get("status") not in {"within_limit", "at_limit", "over_limit"}:
                fixes.append(f"FIX: {p}.status must be one of within_limit, at_limit, over_limit.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    try:
        data = json.loads(output)
    except Exception:
        return ["FIX: Output is not valid JSON."]
    return validate_output(data)


def _compare(exp: Any, cand: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(cand, dict):
            errs.append(f"FAIL: {path} must be an object.")
            return
        if set(exp) != set(cand):
            errs.append(f"FAIL: {path} keys differ.")
            return
        for k in exp:
            _compare(exp[k], cand[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(cand, list):
            errs.append(f"FAIL: {path} must be an array.")
            return
        if len(exp) != len(cand):
            errs.append(f"FAIL: {path} length differs.")
            return
        for i, (e, c) in enumerate(zip(exp, cand)):
            _compare(e, c, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if not isinstance(cand, bool) or exp != cand:
            errs.append(f"FAIL: {path} differs.")
    elif isinstance(exp, (int, float)):
        if not _is_number(cand):
            errs.append(f"FAIL: {path} must be a number.")
        elif abs(exp - cand) > NUMBER_TOL:
            errs.append(f"FAIL: {path} differs.")
    elif isinstance(exp, str):
        if not isinstance(cand, str) or exp != cand:
            errs.append(f"FAIL: {path} differs.")
    elif exp is None:
        if cand is not None:
            errs.append(f"FAIL: {path} differs.")
    else:
        errs.append(f"FAIL: {path} has unsupported expected type.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    try:
        expected = case["expected"]
    except Exception:
        errors.append("FAIL: case expected missing.")
        return errors
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            errors.append("FAIL: expected is not valid JSON.")
            return errors
    try:
        cand = json.loads(output)
    except Exception:
        return errors
    _compare(expected, cand, "answer", errors)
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