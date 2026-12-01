#!/usr/bin/env python3
"""Two-layer checker for rate-metrics-b.

check_runtime sees only the input and the output. check_grade adds hidden checks
against case["expected"]. An empty list means pass.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = ["metric", "formula", "numerator", "denominator", "result", "unit"]
TEXT_KEYS = ["metric", "formula", "unit"]
NUM_KEYS = ["numerator", "denominator", "result"]


def _parse(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty. Return one JSON object."]
    if text.startswith("```"):
        return None, ["FIX: Remove the markdown fences. Return only the raw JSON object."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output is not valid JSON. Return one JSON object with no extra text."]
    if not isinstance(obj, dict):
        return None, ["FIX: The top-level value must be a JSON object."]
    return obj, []


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for k in REQUIRED_KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key \"{k}\".")
    for k in TEXT_KEYS:
        if k in obj and not isinstance(obj[k], str):
            fixes.append(f"FIX: \"{k}\" must be a JSON string.")
    for k in NUM_KEYS:
        if k in obj and not _is_num(obj[k]):
            fixes.append(f"FIX: \"{k}\" must be a JSON number, not a string.")
    extra = set(obj) - set(REQUIRED_KEYS)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    return fixes


def _close(a: float, b: float) -> bool:
    # tolerance below one unit of the last written digit at 2 decimals
    return math.isclose(float(a), float(b), rel_tol=0.0, abs_tol=0.005 - 1e-9)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in TEXT_KEYS:
        if obj[k] != exp[k]:
            errors.append(f"FAIL: \"{k}\" is {obj[k]!r}, expected {exp[k]!r}.")
    for k in NUM_KEYS:
        if not _close(obj[k], exp[k]):
            errors.append(f"FAIL: \"{k}\" is {obj[k]}, expected {exp[k]}.")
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
