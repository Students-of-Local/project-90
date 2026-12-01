#!/usr/bin/env python3
"""Two-layer checker for s0116.

Layer 1 check_runtime sees only input and output. Layer 2 check_grade compares against expected.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["risk_id", "classification", "value_factor", "adjusted_value", "endorsements", "rating_decision"]
TOL = 0.005


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc}). Return one JSON object only, no fences."


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    for k in REQUIRED:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    extra = set(obj) - set(REQUIRED)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    if "classification" in obj and not isinstance(obj["classification"], str):
        fixes.append("FIX: classification must be a string.")
    if "risk_id" in obj and not isinstance(obj["risk_id"], str):
        fixes.append("FIX: risk_id must be a string.")
    for k in ("value_factor", "adjusted_value"):
        if k in obj and not _is_num(obj[k]):
            fixes.append(f"FIX: {k} must be a JSON number, not a string.")
    if "endorsements" in obj:
        e = obj["endorsements"]
        if not isinstance(e, list) or not all(isinstance(x, str) for x in e):
            fixes.append("FIX: endorsements must be an array of strings.")
    if "rating_decision" in obj and not isinstance(obj["rating_decision"], str):
        fixes.append("FIX: rating_decision must be a string.")
    if "value_factor" in obj and _is_num(obj["value_factor"]):
        if not (0 < obj["value_factor"] <= 1):
            fixes.append("FIX: value_factor must be a decimal between 0 and 1.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output.strip())
    for k in REQUIRED:
        if k not in exp:
            continue
        ev, ov = exp[k], obj[k]
        if k in ("value_factor", "adjusted_value"):
            if not _is_num(ov) or abs(float(ov) - float(ev)) >= TOL:
                errors.append(f"FAIL: {k} expected {ev}, got {ov}.")
        elif k == "endorsements":
            if ov != ev:
                errors.append(f"FAIL: endorsements expected {ev}, got {ov}.")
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
    issues = check_runtime(case["input"], output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
