#!/usr/bin/env python3
"""Two-layer checker for the s0794 radiology documentation skill."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["procedure_name", "procedure_date", "radiologist", "performance_status", "interpretation", "outcome"]
STATUS = {"completed", "partial", "cancelled"}
INTERP = {"normal", "abnormal", "indeterminate"}
OUTCOME = {"no complication", "minor complication", "major complication"}


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Output must have exactly the six keys in the required order.")
    if obj.get("performance_status") not in STATUS:
        fixes.append("FIX: performance_status must be completed, partial, or cancelled.")
    if obj.get("interpretation") not in INTERP:
        fixes.append("FIX: interpretation must be normal, abnormal, or indeterminate.")
    if obj.get("outcome") not in OUTCOME:
        fixes.append("FIX: outcome must be no complication, minor complication, or major complication.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]) or obj[k] != exp[k]:
            errors.append(f"FAIL: {k} mismatch (got {obj[k]!r}, expected {exp[k]!r}).")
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
