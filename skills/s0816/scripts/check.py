#!/usr/bin/env python3
"""Deterministic two-layer checker for s0816 (narrative patient summary)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
KEYS = ["patient_name", "visit_date", "summary", "next_visit_days"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except json.JSONDecodeError as exc:
        return None, f"FIX: Output is not valid JSON ({exc.msg})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if sorted(obj.keys()) != sorted(KEYS):
        fixes.append(f"FIX: Output must have exactly the keys {KEYS}.")
    if not isinstance(obj.get("patient_name"), str):
        fixes.append("FIX: patient_name must be a string.")
    if not (isinstance(obj.get("visit_date"), str) and DATE_RE.match(obj.get("visit_date", ""))):
        fixes.append("FIX: visit_date must be YYYY-MM-DD.")
    if not isinstance(obj.get("summary"), str):
        fixes.append("FIX: summary must be a string.")
    nv = obj.get("next_visit_days")
    if not (type(nv) is int and nv >= 0):
        fixes.append("FIX: next_visit_days must be a non-negative integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for key in KEYS:
        ev, ov = exp[key], obj[key]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {key} has wrong JSON type.")
        elif isinstance(ev, float):
            if abs(ev - ov) > 1e-9:
                errors.append(f"FAIL: {key} differs from expected.")
        elif ev != ov:
            errors.append(f"FAIL: {key} differs from expected.")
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
