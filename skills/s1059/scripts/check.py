#!/usr/bin/env python3
"""Two-layer checker for s1059 check preparation records."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["payee", "payment_kind", "check_amount", "due_date", "memo"]
KINDS = {"utility", "tax", "other"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except (json.JSONDecodeError, ValueError):
        return None, "FIX: Output must be a single JSON object."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys payee, payment_kind, check_amount, due_date, memo.")
    if not isinstance(obj.get("check_amount"), (int, float)) or isinstance(obj.get("check_amount"), bool):
        fixes.append("FIX: check_amount must be a JSON number.")
    if obj.get("payment_kind") not in KINDS:
        fixes.append("FIX: payment_kind must be utility, tax or other.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if type(ev) is not type(ov) or ev != ov:
                errors.append(f"FAIL: {k} mismatch")
        elif isinstance(ev, (int, float)):
            if not isinstance(ov, (int, float)) or abs(float(ov) - float(ev)) > 0.005:
                errors.append(f"FAIL: {k} mismatch")
        elif type(ev) is not type(ov) or ev != ov:
            errors.append(f"FAIL: {k} mismatch")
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
