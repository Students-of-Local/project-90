#!/usr/bin/env python3
"""Two-layer checker for s1171."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOL = 0.005


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    for key in ("account_name", "balance", "commission"):
        if key not in obj:
            fixes.append(f"FIX: Missing key `{key}`.")
    if set(obj.keys()) - {"account_name", "balance", "commission"}:
        fixes.append("FIX: Remove extra keys.")
    if not isinstance(obj.get("account_name"), str):
        fixes.append("FIX: account_name must be a string.")
    for key in ("balance", "commission"):
        v = obj.get(key)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            fixes.append(f"FIX: `{key}` must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj["account_name"] != exp["account_name"]:
        errors.append("FAIL: account_name differs.")
    for key in ("balance", "commission"):
        if abs(float(obj[key]) - float(exp[key])) > TOL:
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
