#!/usr/bin/env python3
"""Two-layer checker for s0816."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VISIT_TYPES = {"prenatal", "postpartum", "gynecologic", "labor_delivery"}
REQUIRED = ["summary", "patient_id", "visit_type", "key_findings"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    fixes = []
    for key in REQUIRED:
        if key not in obj:
            fixes.append(f"FIX: Missing key {key}.")
    extra = set(obj) - set(REQUIRED)
    for key in sorted(extra):
        fixes.append(f"FIX: Remove unexpected key {key}.")
    return obj, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if obj.get("visit_type") not in VISIT_TYPES:
        fixes.append("FIX: visit_type must be one of prenatal, postpartum, gynecologic, labor_delivery.")
    if not isinstance(obj.get("key_findings"), list):
        fixes.append("FIX: key_findings must be a list of strings.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, _ = _parse(output)
    if obj is None or errors:
        return errors or ["FAIL: unparseable output."]
    exp = case["expected"]
    for key in REQUIRED:
        if type(obj[key]) is not type(exp[key]):
            errors.append(f"FAIL: type mismatch for {key}.")
        elif obj[key] != exp[key]:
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
