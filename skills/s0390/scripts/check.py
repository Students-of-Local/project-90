#!/usr/bin/env python3
"""Two-layer checker for s0390 (drawing callout -> limits JSON).

Layer 1 (runtime): sees only the input and the answer; returns FIX: lines.
Layer 2 (grade): runtime checks + exact comparison with case["expected"].
Numbers are compared with tolerance 0.0004 (answers have 3 decimals).
Text fields are compared exactly (case and spacing matter).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = ["drawing_number", "unit", "material", "quantity", "max_limit", "min_limit", "tolerance_band", "status"]
ENUMS = {
    "unit": ["mm", "in"],
    "material": ["aluminum", "steel", "brass", "titanium"],
    "status": ["accept", "reject"],
}
NUMS = ["max_limit", "min_limit", "tolerance_band"]
TOL = 0.0004


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _isint(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _parse(output: str):
    s = output.strip()
    if s.startswith("```"):
        lines = s.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        s = "\n".join(lines).strip()
    try:
        return json.loads(s), None
    except Exception:
        return None, "FIX: Output must be one valid JSON object and nothing else."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object like {\"drawing_number\": ...}."]
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key \"{k}\".")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Remove unknown key \"{k}\".")
    if fixes:
        return fixes
    if not isinstance(obj["drawing_number"], str) or not obj["drawing_number"]:
        fixes.append("FIX: drawing_number must be a non-empty string copied from the input.")
    else:
        text = case_input if isinstance(case_input, str) else json.dumps(case_input)
        if obj["drawing_number"] not in text:
            fixes.append("FIX: drawing_number must be copied exactly as written in the input.")
    for k, allowed in ENUMS.items():
        if not isinstance(obj[k], str) or obj[k] not in allowed:
            fixes.append(f"FIX: {k} must be one of {allowed} (lowercase string).")
    if not _isint(obj["quantity"]):
        fixes.append("FIX: quantity must be a whole number without quotes or decimal point.")
    elif obj["quantity"] < 1:
        fixes.append("FIX: quantity must be at least 1.")
    for k in NUMS:
        if not _isnum(obj[k]):
            fixes.append(f"FIX: {k} must be a JSON number (no quotes).")
    if fixes:
        return fixes
    if obj["max_limit"] < obj["min_limit"]:
        fixes.append("FIX: max_limit must not be less than min_limit (min = nominal - minus tolerance).")
    if obj["tolerance_band"] < 0:
        fixes.append("FIX: tolerance_band must not be negative (plus + minus tolerance).")
    if abs((obj["max_limit"] - obj["min_limit"]) - obj["tolerance_band"]) > 0.0015:
        fixes.append("FIX: max_limit - min_limit must equal tolerance_band.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case.get("input"), output))
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            expected = None
    if not isinstance(expected, dict):
        errors.append("FAIL: case has no expected answer object.")
        return errors
    obj, err = _parse(output if isinstance(output, str) else "")
    if err or not isinstance(obj, dict):
        errors.append("FAIL: output is not a JSON object.")
        return errors
    for k in obj:
        if k not in expected:
            errors.append(f"FAIL: unexpected key {k}.")
    for k, exp in expected.items():
        if k not in obj:
            errors.append(f"FAIL: missing key {k}.")
            continue
        got = obj[k]
        if isinstance(exp, bool):
            if not isinstance(got, bool) or got != exp:
                errors.append(f"FAIL: {k} wrong.")
        elif isinstance(exp, str):
            if not isinstance(got, str) or got != exp:
                errors.append(f"FAIL: {k} expected {exp!r}, got {got!r}.")
        elif _isint(exp) and k == "quantity":
            if not _isint(got) or got != exp:
                errors.append(f"FAIL: {k} expected {exp!r}, got {got!r}.")
        elif _isnum(exp):
            if not _isnum(got) or abs(got - exp) > TOL:
                errors.append(f"FAIL: {k} expected {exp!r}, got {got!r}.")
        else:
            if got != exp:
                errors.append(f"FAIL: {k} wrong.")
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
