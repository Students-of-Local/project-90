#!/usr/bin/env python3
"""Two-layer checker for s1485: carrier program compliance examination."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = ["carrier_name", "program_name", "standard_name", "items", "compliant_count", "non_compliant_count"]
ALLOWED_COMPLIANCE = {"compliant", "non_compliant"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    for k in REQUIRED_KEYS:
        if k not in data:
            fixes.append(f"FIX: Missing key {k}.")
    extra = set(data) - set(REQUIRED_KEYS)
    if extra:
        fixes.append(f"FIX: Remove extra keys {sorted(extra)}.")
    items = data.get("items")
    if isinstance(items, list):
        for it in items:
            if not isinstance(it, dict) or it.get("compliance") not in ALLOWED_COMPLIANCE:
                fixes.append("FIX: Each item compliance must be compliant or non_compliant.")
                break
        c = sum(1 for it in items if isinstance(it, dict) and it.get("compliance") == "compliant")
        n = sum(1 for it in items if isinstance(it, dict) and it.get("compliance") == "non_compliant")
        if data.get("compliant_count") != c or data.get("non_compliant_count") != n:
            fixes.append("FIX: Counts must match the number of compliant and non_compliant items.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    exp = case["expected"]
    for k in REQUIRED_KEYS:
        if type(data.get(k)) is not type(exp.get(k)):
            errors.append(f"FAIL: Field {k} has wrong type.")
        elif data.get(k) != exp.get(k):
            errors.append(f"FAIL: Field {k} differs from expected.")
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
