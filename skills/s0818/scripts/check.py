#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["clinic", "appointments_scheduled", "next_appointment_date", "payments_accepted_total", "payment_method", "budget_status", "budget_variance"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:
        return None, f"FIX: Output must be a single JSON object ({e})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    if obj.get("budget_status") not in ("under", "within", "over"):
        fixes.append("FIX: budget_status must be under, within or over.")
    if obj.get("payment_method") not in ("card", "cash", "check", "invoice"):
        fixes.append("FIX: payment_method must be card, cash, check or invoice.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} wrong type.")
        elif isinstance(ev, float):
            if abs(ev - ov) > 1e-6:
                errors.append(f"FAIL: {k} expected {ev} got {ov}.")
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
