#!/usr/bin/env python3
"""Two-layer checker for s0144."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = ("subject", "body")


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single JSON object with no extra text."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, errs = _parse(output)
    if errs:
        return errs
    for k in REQUIRED_KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
        elif not isinstance(obj[k], str):
            fixes.append(f"FIX: Key '{k}' must be a string.")
    extra = set(obj) - set(REQUIRED_KEYS)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in REQUIRED_KEYS:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: '{k}' has wrong type.")
        elif obj[k] != exp[k]:
            errors.append(f"FAIL: '{k}' does not match expected value.")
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
