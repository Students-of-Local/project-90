#!/usr/bin/env python3
"""Deterministic two-layer checker for skill s1483 (aircraft compartment load weights).

Layer 1 (runtime): sees ONLY case["input"] and the candidate output; returns FIX: lines.
Layer 2 (grade):   Layer 1 + hidden comparison against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

NUM_TOL = 1e-6
TOP_KEYS = {"tail_number", "flight_number", "compartments", "total_load_kg", "overall_status"}
COMP_KEYS = {
    "name",
    "container_id",
    "tare_kg",
    "load_weight_kg",
    "max_gross_kg",
    "remaining_kg",
    "status",
}
COMP_STATUS = {"within_limit", "over_limit"}
OVERALL_STATUS = {"within_limits", "over_limit"}
NUM_FIELDS = ("tare_kg", "load_weight_kg", "max_gross_kg", "remaining_kg")


def _is_num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    try:
        data = json.loads(output.strip())
    except Exception:
        return ["FIX: Output is not one JSON object (no fences, no prose, no trailing junk)."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    if set(data.keys()) != TOP_KEYS:
        return [
            "FIX: Keys must be exactly: tail_number, flight_number, compartments, total_load_kg, overall_status."
        ]
    for key in ("tail_number", "flight_number"):
        if not isinstance(data[key], str):
            fixes.append(f"FIX: {key} must be a string copied character for character from the input.")
    rows = case_input.get("compartments", []) if isinstance(case_input, dict) else []
    if not isinstance(data["compartments"], list):
        fixes.append("FIX: compartments must be a list with one object per chart row, in chart order.")
    else:
        if len(data["compartments"]) != len(rows):
            fixes.append("FIX: compartments must have exactly one object per chart row, in chart order.")
        for i, item in enumerate(data["compartments"]):
            if not isinstance(item, dict) or set(item.keys()) != COMP_KEYS:
                fixes.append(f"FIX: compartments[{i}] must have exactly the seven keys of the skeleton.")
                continue
            for key in ("name", "container_id"):
                if not isinstance(item[key], str):
                    fixes.append(f"FIX: compartments[{i}].{key} must be a string copied from the chart row.")
            for key in NUM_FIELDS:
                if not _is_num(item[key]):
                    fixes.append(f"FIX: compartments[{i}].{key} must be a number with one decimal.")
            status = item["status"]
            if not isinstance(status, str) or status not in COMP_STATUS:
                fixes.append(f'FIX: compartments[{i}].status must be "within_limit" or "over_limit".')
    if not _is_num(data["total_load_kg"]):
        fixes.append("FIX: total_load_kg must be a number with one decimal.")
    overall = data["overall_status"]
    if not isinstance(overall, str) or overall not in OVERALL_STATUS:
        fixes.append('FIX: overall_status must be "within_limits" or "over_limit".')
    return fixes


def _compare(expected: Any, got: Any, path: str, errs: list[str]) -> None:
    if _is_num(expected):
        if not _is_num(got):
            errs.append(f"FAIL: {path} must be a number.")
        elif abs(float(expected) - float(got)) > NUM_TOL:
            errs.append(f"FAIL: {path} must be {expected}.")
        return
    if isinstance(expected, str):
        if not isinstance(got, str) or expected != got:
            errs.append(f"FAIL: {path} must be {expected!r}.")
        return
    if isinstance(expected, list):
        if not isinstance(got, list) or len(expected) != len(got):
            errs.append(f"FAIL: {path} must be a list of {len(expected)} items.")
            return
        for i in range(len(expected)):
            _compare(expected[i], got[i], f"{path}[{i}]", errs)
        return
    if isinstance(expected, dict):
        if not isinstance(got, dict) or set(expected.keys()) != set(got.keys()):
            errs.append(f"FAIL: {path} must have exactly the expected keys.")
            return
        for key in expected:
            _compare(expected[key], got[key], f"{path}.{key}", errs)
        return
    errs.append(f"FAIL: {path} has an unsupported expected value.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case.get("expected")
    if not isinstance(output, str) or not output.strip():
        return errors
    try:
        got = json.loads(output.strip())
    except Exception:
        return errors
    if expected is None:
        return errors
    _compare(expected, got, "output", errors)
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
