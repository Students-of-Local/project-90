#!/usr/bin/env python3
"""Two-layer checker for s0841 medical record compilation."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["patient_id", "visit_date", "condition", "treatment", "record_count", "record_status"]
STATUSES = {"complete", "pending", "incomplete"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    try:
        obj = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return None, ["FIX: Output must be a single valid JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Keys must be exactly patient_id, visit_date, condition, treatment, record_count, record_status in that order.")
    rc = obj.get("record_count")
    if not (isinstance(rc, int) and not isinstance(rc, bool)):
        fixes.append("FIX: record_count must be an integer, not a string.")
    if obj.get("record_status") not in STATUSES:
        fixes.append("FIX: record_status must be one of complete, pending, incomplete.")
    for k in ("patient_id", "visit_date", "condition", "treatment"):
        if not isinstance(obj.get(k), str):
            fixes.append(f"FIX: {k} must be a string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, _ = _parse(output)
    if obj is None:
        return errors or ["FAIL: unparseable output"]
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp.get(k), obj.get(k)
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} has wrong type")
        elif isinstance(ev, float):
            if abs(ev - ov) > 1e-9:
                errors.append(f"FAIL: {k} differs")
        elif ev != ov:
            errors.append(f"FAIL: {k} differs")
    if set(obj.keys()) - set(KEYS):
        errors.append("FAIL: extra keys")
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
