#!/usr/bin/env python3
"""Two-layer checker for s1014."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict) or set(data.keys()) != {"positions"}:
        fixes.append("FIX: Top-level object must have exactly the key 'positions'.")
        return fixes
    if not isinstance(data["positions"], list):
        fixes.append("FIX: 'positions' must be an array.")
        return fixes
    for i, p in enumerate(data["positions"]):
        if not isinstance(p, dict) or set(p.keys()) != {"instrument", "side", "quantity", "realized_result"}:
            fixes.append(f"FIX: Position {i} must have exactly instrument, side, quantity, realized_result.")
            continue
        if p["side"] not in ("long", "short"):
            fixes.append(f"FIX: Position {i} side must be 'long' or 'short'.")
        if type(p["quantity"]) is not int:
            fixes.append(f"FIX: Position {i} quantity must be an integer.")
        if type(p["realized_result"]) not in (int, float):
            fixes.append(f"FIX: Position {i} realized_result must be a number.")
        if not isinstance(p["instrument"], str):
            fixes.append(f"FIX: Position {i} instrument must be a string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got = json.loads(output)
    exp = case["expected"]
    if len(got["positions"]) != len(exp["positions"]):
        errors.append("FAIL: wrong number of positions.")
        return errors
    for g, e in zip(got["positions"], exp["positions"]):
        if g["instrument"] != e["instrument"]:
            errors.append("FAIL: instrument mismatch.")
        if g["side"] != e["side"]:
            errors.append("FAIL: side mismatch.")
        if type(g["quantity"]) is not int or g["quantity"] != e["quantity"]:
            errors.append("FAIL: quantity mismatch.")
        if abs(float(g["realized_result"]) - float(e["realized_result"])) > 1e-6:
            errors.append("FAIL: realized_result mismatch.")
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
