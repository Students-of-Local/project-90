#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["applicant_name", "license_type", "complete", "accurate", "qualified", "missing_fields", "issues"]
ISSUE_VALUES = {"incomplete_fields", "underage", "residency_not_met", "fee_short", "background_not_cleared"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return None, ["FIX: Output must be a single JSON object with no surrounding text or fences."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    fixes: list[str] = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys: " + ", ".join(KEYS) + ".")
    return obj, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if obj.get("complete") not in ("yes", "no"):
        fixes.append("FIX: complete must be \"yes\" or \"no\".")
    if obj.get("accurate") not in ("yes", "no"):
        fixes.append("FIX: accurate must be \"yes\" or \"no\".")
    if obj.get("qualified") not in ("yes", "no"):
        fixes.append("FIX: qualified must be \"yes\" or \"no\".")
    mf = obj.get("missing_fields")
    if not isinstance(mf, int) or isinstance(mf, bool) or mf < 0:
        fixes.append("FIX: missing_fields must be a non-negative integer.")
    issues = obj.get("issues")
    if not isinstance(issues, list) or any(i not in ISSUE_VALUES for i in issues):
        fixes.append("FIX: issues must be a list using only the allowed issue labels.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: {k} has wrong type.")
        elif obj[k] != exp[k]:
            errors.append(f"FAIL: {k} expected {exp[k]!r} got {obj[k]!r}.")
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
