#!/usr/bin/env python3
"""Deterministic checker for s1300: weatherization income eligibility."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

FIELDS = ["participant_name", "household_size", "annual_income", "income_limit", "percent_of_limit", "eligibility"]
ELIGIBILITY = {"eligible", "ineligible"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output bare JSON."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if set(obj.keys()) != set(FIELDS):
        fixes.append("FIX: Output must contain exactly these keys: " + ", ".join(FIELDS) + ".")
        return fixes
    if not isinstance(obj["household_size"], int) or isinstance(obj["household_size"], bool):
        fixes.append("FIX: household_size must be an integer JSON number, not a string.")
    for k in ("annual_income", "income_limit", "percent_of_limit"):
        v = obj[k]
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(float(v)):
            fixes.append(f"FIX: {k} must be a finite JSON number.")
    if obj["eligibility"] not in ELIGIBILITY:
        fixes.append("FIX: eligibility must be 'eligible' or 'ineligible'.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in FIELDS:
        a, e = obj[k], exp[k]
        if isinstance(e, str):
            if not isinstance(a, str) or a != e:
                errors.append(f"FAIL: {k} expected {e!r} got {a!r}")
        elif isinstance(e, bool):
            if not isinstance(a, bool) or a != e:
                errors.append(f"FAIL: {k} expected {e!r} got {a!r}")
        elif isinstance(e, int):
            if not isinstance(a, int) or isinstance(a, bool) or a != e:
                errors.append(f"FAIL: {k} expected {e!r} got {a!r}")
        else:
            if not isinstance(a, (int, float)) or isinstance(a, bool):
                errors.append(f"FAIL: {k} expected number got {a!r}")
            elif abs(float(a) - float(e)) > 0.05 and k == "percent_of_limit":
                errors.append(f"FAIL: {k} expected {e!r} got {a!r}")
            elif abs(float(a) - float(e)) > 1e-9:
                errors.append(f"FAIL: {k} expected {e!r} got {a!r}")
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
