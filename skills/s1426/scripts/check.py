#!/usr/bin/env python3
"""Two-layer checker for the s1426 inventory reconciliation skill."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FIELDS = [
    "depot", "part_no", "book_balance", "variance", "variance_status",
    "stock_position", "reorder_needed", "reorder_quantity", "reorder_value",
    "usable_for_issue",
]
INT_FIELDS = {"book_balance", "variance", "stock_position", "reorder_quantity"}
STR_FIELDS = {"depot", "part_no", "variance_status", "reorder_needed", "usable_for_issue"}


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    text = output.strip()
    if not text:
        return ["FIX: Output is empty."]
    if text.startswith("```"):
        fixes.append("FIX: Remove markdown fences; output only the JSON object.")
    try:
        obj = json.loads(text.strip("`").strip())
    except json.JSONDecodeError:
        fixes.append("FIX: Output must be a single valid JSON object.")
        return fixes
    if not isinstance(obj, dict):
        fixes.append("FIX: Output must be a JSON object.")
        return fixes
    for k in FIELDS:
        if k not in obj:
            fixes.append(f"FIX: Missing field {k}.")
    for k in obj:
        if k not in FIELDS:
            fixes.append(f"FIX: Unexpected field {k}.")
    for k in INT_FIELDS:
        if k in obj and not _is_int(obj[k]):
            fixes.append(f"FIX: {k} must be an integer.")
    if "reorder_value" in obj and not (isinstance(obj["reorder_value"], (int, float)) and not isinstance(obj["reorder_value"], bool)):
        fixes.append("FIX: reorder_value must be a number.")
    for k in STR_FIELDS:
        if k in obj and not isinstance(obj[k], str):
            fixes.append(f"FIX: {k} must be a string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip().strip("`").strip())
    exp = case["expected"]
    for k in FIELDS:
        ev = exp[k]
        ov = obj[k]
        if isinstance(ev, float):
            if not (isinstance(ov, (int, float)) and not isinstance(ov, bool)):
                errors.append(f"FAIL: {k} type mismatch.")
            elif abs(float(ov) - ev) > 0.005:
                errors.append(f"FAIL: {k} expected {ev}, got {ov}.")
        elif isinstance(ev, int) and not isinstance(ev, bool):
            if not _is_int(ov) or ov != ev:
                errors.append(f"FAIL: {k} expected {ev}, got {ov!r}.")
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
