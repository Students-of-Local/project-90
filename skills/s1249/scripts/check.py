#!/usr/bin/env python3
"""Deterministic checker for s1249 license application verification."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["applicant_name", "complete", "accurate", "qualified", "status"]


def _parse(output: str):
    try:
        return json.loads(output.strip()), []
    except Exception:
        return None, ["FIX: Output must be a single JSON object with no surrounding text."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Keys must be exactly applicant_name, complete, accurate, qualified, status in that order.")
    for k in ("complete", "accurate", "qualified"):
        if k in obj and not isinstance(obj[k], bool):
            fixes.append(f"FIX: {k} must be true or false (JSON boolean).")
    if obj.get("status") not in ("submitted", "withdrawn"):
        fixes.append("FIX: status must be \"submitted\" or \"withdrawn\".")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} has wrong JSON type.")
        elif ev != ov:
            errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}.")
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
