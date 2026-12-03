#!/usr/bin/env python3
"""Two-layer checker for s1212: read a job order into type, quantity, materials."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

WORK_TYPES = {"printing", "copying", "collating", "binding", "laminating", "mailing_prep", "other"}
KEYS = ["order_number", "work_type", "quantity", "unit", "materials"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output only the JSON object."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Use exactly the keys order_number, work_type, quantity, unit, materials.")
        return fixes
    if not isinstance(obj["order_number"], str):
        fixes.append("FIX: order_number must be a string.")
    if obj["work_type"] not in WORK_TYPES:
        fixes.append("FIX: work_type must be one of the allowed enum values.")
    if not _is_int(obj["quantity"]):
        fixes.append("FIX: quantity must be an integer without separators.")
    if not isinstance(obj["unit"], str):
        fixes.append("FIX: unit must be a string.")
    if not isinstance(obj["materials"], list):
        fixes.append("FIX: materials must be an array.")
    else:
        for m in obj["materials"]:
            if not isinstance(m, dict) or set(m.keys()) != {"name", "amount"}:
                fixes.append("FIX: each material needs exactly name and amount.")
                break
            if not isinstance(m["name"], str) or not _is_int(m["amount"]):
                fixes.append("FIX: material name must be a string and amount an integer.")
                break
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if obj["order_number"] != exp["order_number"]:
        errors.append("FAIL: order_number differs.")
    if obj["work_type"] != exp["work_type"]:
        errors.append("FAIL: work_type differs.")
    if obj["quantity"] != exp["quantity"]:
        errors.append("FAIL: quantity differs.")
    if obj["unit"] != exp["unit"]:
        errors.append("FAIL: unit differs.")
    if obj["materials"] != exp["materials"]:
        errors.append("FAIL: materials differ.")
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
