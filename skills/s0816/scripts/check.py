#!/usr/bin/env python3
"""Two-layer checker for s0816."""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
KEYS = {"record_entry", "provider_summary", "next_visit_date"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except json.JSONDecodeError as e:
        return None, f"FIX: Output is not valid JSON ({e.msg})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    if set(data.keys()) != KEYS:
        fixes.append("FIX: Output must have exactly the keys record_entry, provider_summary, next_visit_date.")
    for k in KEYS:
        if k in data and not isinstance(data[k], str):
            fixes.append(f"FIX: {k} must be a string.")
    nv = data.get("next_visit_date")
    if isinstance(nv, str):
        if not DATE_RE.match(nv):
            fixes.append("FIX: next_visit_date must be YYYY-MM-DD.")
        else:
            try:
                date.fromisoformat(nv)
            except ValueError:
                fixes.append("FIX: next_visit_date is not a valid calendar date.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    data = json.loads(output)
    for k in KEYS:
        if type(data[k]) is not type(exp[k]):
            errors.append(f"FAIL: {k} has wrong type.")
        elif data[k] != exp[k]:
            errors.append(f"FAIL: {k} does not match expected.")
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
