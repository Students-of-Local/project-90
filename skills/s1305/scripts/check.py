#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

NUM_FIELDS = ("materials_subtotal", "labor_total", "markup_amount", "grand_total")
STR_FIELDS = ("client", "job_name")
KEYS = ("client", "job_name", "materials_subtotal", "labor_total", "markup_amount", "grand_total")


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as e:
        return None, f"FIX: Output is not valid JSON ({e})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    missing = [k for k in KEYS if k not in obj]
    if missing:
        fixes.append(f"FIX: Missing keys: {', '.join(missing)}.")
    for k in NUM_FIELDS:
        if k in obj and (not isinstance(obj[k], (int, float)) or isinstance(obj[k], bool)):
            fixes.append(f"FIX: {k} must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if set(obj.keys()) != set(KEYS):
        errors.append("FAIL: Key set does not match.")
    for k in STR_FIELDS:
        if not isinstance(obj.get(k), str) or obj[k] != exp[k]:
            errors.append(f"FAIL: {k} mismatch.")
    for k in NUM_FIELDS:
        v = obj.get(k)
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            errors.append(f"FAIL: {k} wrong type.")
            continue
        tol = 0.005
        if abs(float(v) - float(exp[k])) > tol:
            errors.append(f"FAIL: {k} value mismatch.")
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
