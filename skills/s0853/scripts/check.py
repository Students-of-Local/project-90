#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = ["patient_name", "drug_name", "strength_mg", "dose_units",
        "frequency_per_day", "quantity", "refills", "prescriber_name"]
INT_KEYS = ["dose_units", "frequency_per_day", "quantity", "refills"]
STR_KEYS = ["patient_name", "drug_name", "prescriber_name"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    try:
        obj = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return None, ["FIX: Output must be a single valid JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _shape(obj: dict) -> list[str]:
    errs: list[str] = []
    extra = set(obj) - set(KEYS)
    missing = set(KEYS) - set(obj)
    if extra:
        errs.append(f"FIX: Remove unexpected keys: {sorted(extra)}.")
    if missing:
        errs.append(f"FIX: Add missing keys: {sorted(missing)}.")
    for k in STR_KEYS:
        if k in obj and not (isinstance(obj[k], str) and obj[k].strip()):
            errs.append(f"FIX: {k} must be a non-empty string.")
    for k in INT_KEYS:
        v = obj.get(k)
        if k in obj and (not isinstance(v, int) or isinstance(v, bool)):
            errs.append(f"FIX: {k} must be an integer, not a string or float.")
    v = obj.get("strength_mg")
    if "strength_mg" in obj and (not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v)):
        errs.append("FIX: strength_mg must be a finite number.")
    return errs


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, errs = _parse(output)
    if obj is None:
        return errs
    return _shape(obj)


def _same(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, float) or isinstance(b, float):
        tol = 0.5e-3 if isinstance(b, float) else 0.0
        return abs(a - b) <= tol
    if isinstance(a, str):
        return a.strip() == b.strip()
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        if not _same(obj.get(k), exp.get(k)):
            errors.append(f"FAIL: {k} expected {exp.get(k)!r} got {obj.get(k)!r}")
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
