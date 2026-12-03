#!/usr/bin/env python3
"""Two-layer checker for s1147 (cage check cashing and advances)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["patron_name", "check_decision", "advance_decision", "cash_paid"]
CHECK_VALUES = {"cashed", "refused", "held"}
ADV_VALUES = {"approved", "denied"}


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as e:  # noqa: BLE001
        return None, f"FIX: Output must be a single JSON object; parse error: {e}."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append(f"FIX: Missing keys: {missing}.")
    if extra:
        fixes.append(f"FIX: Remove extra keys: {extra}.")
    if obj.get("check_decision") not in CHECK_VALUES:
        fixes.append("FIX: check_decision must be cashed, refused, or held.")
    if obj.get("advance_decision") not in ADV_VALUES:
        fixes.append("FIX: advance_decision must be approved or denied.")
    cp = obj.get("cash_paid")
    if not (isinstance(cp, int) and not isinstance(cp, bool) and cp >= 0):
        fixes.append("FIX: cash_paid must be a non-negative integer with no symbols.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output.strip())
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} type mismatch.")
        elif isinstance(ev, float):
            if abs(ev - ov) > 1e-9:
                errors.append(f"FAIL: {k} value mismatch.")
        elif ev != ov:
            errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}.")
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
