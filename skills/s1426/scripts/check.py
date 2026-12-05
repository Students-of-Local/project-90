#!/usr/bin/env python3
"""Two-layer checker for s1426: biomass parts inventory."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

STATUSES = {"below_reorder", "at_or_above_reorder"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception:
        return None, ["FIX: Output is not valid JSON. Return only one JSON object."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(data, dict) or set(data.keys()) != {"parts"}:
        return ["FIX: Top-level object must have exactly the key `parts`."]
    if not isinstance(data["parts"], list):
        return ["FIX: `parts` must be an array."]
    for i, p in enumerate(data["parts"]):
        if not isinstance(p, dict) or set(p.keys()) != {"part_number", "description", "status", "order_quantity", "on_hand_value"}:
            fixes.append(f"FIX: Part {i} must have exactly the five required keys.")
            continue
        if p["status"] not in STATUSES:
            fixes.append(f"FIX: Part {i} status must be below_reorder or at_or_above_reorder.")
        if type(p["order_quantity"]) is not int:
            fixes.append(f"FIX: Part {i} order_quantity must be an integer.")
        if type(p["on_hand_value"]) not in (int, float):
            fixes.append(f"FIX: Part {i} on_hand_value must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    exp = case["expected"]
    if len(data["parts"]) != len(exp["parts"]):
        return ["FAIL: wrong number of parts"]
    for i, (got, want) in enumerate(zip(data["parts"], exp["parts"])):
        if got["part_number"] != want["part_number"]:
            errors.append(f"FAIL: part {i} part_number")
        if got["description"] != want["description"]:
            errors.append(f"FAIL: part {i} description")
        if got["status"] != want["status"]:
            errors.append(f"FAIL: part {i} status")
        if type(got["order_quantity"]) is not int or got["order_quantity"] != want["order_quantity"]:
            errors.append(f"FAIL: part {i} order_quantity")
        tol = 0.005
        if not math.isclose(float(got["on_hand_value"]), float(want["on_hand_value"]), abs_tol=tol):
            errors.append(f"FAIL: part {i} on_hand_value")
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
