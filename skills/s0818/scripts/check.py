#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _check_type_and_val(val: Any, exp: Any, path: str, errors: list[str]) -> None:
    if type(val) != type(exp):
        if isinstance(exp, (int, float)) and isinstance(val, (int, float)):
            if isinstance(exp, int) and not isinstance(val, int):
                if not (isinstance(val, float) and val.is_integer()):
                    errors.append(f"FAIL: {path} expected int {exp}, got float {val}")
                    return
        else:
            errors.append(f"FAIL: {path} type mismatch: expected {type(exp).__name__}, got {type(val).__name__}")
            return

    if isinstance(exp, dict):
        if not isinstance(val, dict):
            errors.append(f"FAIL: {path} is not a dict")
            return
        if set(exp.keys()) != set(val.keys()):
            errors.append(f"FAIL: {path} keys mismatch: expected {set(exp.keys())}, got {set(val.keys())}")
            return
        for k in exp:
            _check_type_and_val(val[k], exp[k], f"{path}.{k}", errors)
    elif isinstance(exp, list):
        if not isinstance(val, list):
            errors.append(f"FAIL: {path} is not a list")
            return
        if len(exp) != len(val):
            errors.append(f"FAIL: {path} length mismatch: expected {len(exp)}, got {len(val)}")
            return
        for i, (v_elem, e_elem) in enumerate(zip(val, exp)):
            _check_type_and_val(v_elem, e_elem, f"{path}[{i}]", errors)
    elif isinstance(exp, float):
        if abs(val - exp) > 1e-4:
            errors.append(f"FAIL: {path} float mismatch: expected {exp}, got {val}")
    else:
        if val != exp:
            errors.append(f"FAIL: {path} value mismatch: expected {exp!r}, got {val!r}")


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    trimmed = output.strip()
    if not trimmed:
        fixes.append("FIX: Output is empty.")
        return fixes
    try:
        parsed = json.loads(trimmed)
    except Exception as exc:
        fixes.append(f"FIX: Output is not valid JSON: {exc}")
        return fixes
    if not isinstance(parsed, dict):
        fixes.append("FIX: Output must be a JSON object.")
        return fixes

    required_keys = {
        "clinic_name",
        "scheduled_appointments",
        "payment_reconciliation",
        "budget_analysis",
        "records_management",
    }
    missing = required_keys - set(parsed.keys())
    if missing:
        fixes.append(f"FIX: Missing required top-level keys: {sorted(missing)}")
    extra = set(parsed.keys()) - required_keys
    if extra:
        fixes.append(f"FIX: Unexpected top-level keys: {sorted(extra)}")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    parsed = json.loads(output.strip())
    expected = case.get("expected")
    if expected is not None:
        _check_type_and_val(parsed, expected, "root", errors)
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
