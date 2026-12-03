#!/usr/bin/env python3
"""Two-layer checker for s1256."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATES = {"overdue", "due_within_7_days", "on_track", "closed"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:
        return None, f"FIX: Output is not valid JSON ({e})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    if set(obj.keys()) != {"office", "review_date", "items"}:
        fixes.append("FIX: Top-level keys must be exactly office, review_date, items.")
    items = obj.get("items")
    if not isinstance(items, list):
        fixes.append("FIX: items must be an array.")
        return fixes
    for i, it in enumerate(items):
        if not isinstance(it, dict) or set(it.keys()) != {"reference", "follow_up_state"}:
            fixes.append(f"FIX: items[{i}] must have exactly reference and follow_up_state.")
        elif it["follow_up_state"] not in STATES:
            fixes.append(f"FIX: items[{i}].follow_up_state must be one of {sorted(STATES)}.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj["office"]) is not str or obj["office"] != exp["office"]:
        errors.append("FAIL: office mismatch.")
    if type(obj["review_date"]) is not str or obj["review_date"] != exp["review_date"]:
        errors.append("FAIL: review_date mismatch.")
    eitems = exp["items"]
    if type(obj["items"]) is not list or len(obj["items"]) != len(eitems):
        errors.append("FAIL: items length mismatch.")
        return errors
    for i, (g, e) in enumerate(zip(obj["items"], eitems)):
        if type(g["reference"]) is not str or g["reference"] != e["reference"]:
            errors.append(f"FAIL: items[{i}].reference mismatch.")
        if type(g["follow_up_state"]) is not str or g["follow_up_state"] != e["follow_up_state"]:
            errors.append(f"FAIL: items[{i}].follow_up_state mismatch.")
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
