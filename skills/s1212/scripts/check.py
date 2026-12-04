#!/usr/bin/env python3
"""Two-layer checker for s1212: job order reading."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

WORK_TYPES = {"printing", "copying", "collating", "binding", "laminating", "cutting", "folding", "other"}
UNITS = {"copies", "pages", "sheets", "sets", "units"}
KEYS = ["job_id", "work_type", "quantity", "unit", "materials"]


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception:
        return None, ["FIX: Output must be a single JSON object with no fences or prose."]


def _is_int(v: Any) -> bool:
    return type(v) is int


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key `{k}`.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Remove unknown key `{k}`.")
    if fixes:
        return fixes
    if not isinstance(obj["job_id"], str):
        fixes.append("FIX: `job_id` must be a string.")
    if obj["work_type"] not in WORK_TYPES:
        fixes.append("FIX: `work_type` must be one of the allowed work types.")
    if not _is_int(obj["quantity"]) or obj["quantity"] < 0:
        fixes.append("FIX: `quantity` must be a non-negative integer with no commas.")
    if obj["unit"] not in UNITS:
        fixes.append("FIX: `unit` must be one of copies, pages, sheets, sets, units.")
    if not isinstance(obj["materials"], list):
        fixes.append("FIX: `materials` must be an array.")
    else:
        for i, m in enumerate(obj["materials"]):
            if not isinstance(m, dict) or set(m) != {"name", "quantity"}:
                fixes.append(f"FIX: materials[{i}] must have exactly `name` and `quantity`.")
            elif not isinstance(m["name"], str) or not _is_int(m["quantity"]) or m["quantity"] < 0:
                fixes.append(f"FIX: materials[{i}] has a wrong type.")
    return fixes


def _same(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return set(a) == set(b) and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        if not _same(obj[k], exp[k]):
            errors.append(f"FAIL: `{k}` does not match the expected value.")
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
