#!/usr/bin/env python3
"""Two-layer checker for s0346."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["change_type", "site", "device", "date", "owner", "summary", "steps"]
STR_FIELDS = ["change_type", "site", "device", "date", "owner", "summary"]
CHANGE_TYPES = {"installation", "modification", "removal"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for key in REQUIRED:
        if key not in obj:
            fixes.append(f"FIX: Missing key '{key}'.")
    for key in obj:
        if key not in REQUIRED:
            fixes.append(f"FIX: Remove unexpected key '{key}'.")
    for key in STR_FIELDS:
        if key in obj and type(obj[key]) is not str:
            fixes.append(f"FIX: '{key}' must be a string.")
    if "change_type" in obj and obj["change_type"] not in CHANGE_TYPES:
        fixes.append("FIX: change_type must be installation, modification or removal.")
    if "steps" in obj:
        if type(obj["steps"]) is not list:
            fixes.append("FIX: steps must be an array.")
        elif not all(type(s) is str for s in obj["steps"]):
            fixes.append("FIX: every step must be a string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for key in REQUIRED:
        if type(obj[key]) is not type(exp[key]):
            errors.append(f"FAIL: type mismatch on '{key}'.")
        elif obj[key] != exp[key]:
            errors.append(f"FAIL: '{key}' differs from expected.")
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
