#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

ACTIONS = {"schedule_appointment", "accept_payment", "budget_entry", "maintain_record"}


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as e:
        return None, f"FIX: Output must be a single JSON object: {e}"


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != {"action", "client", "amount"}:
        fixes.append("FIX: Use exactly the keys action, client, amount.")
    if obj.get("action") not in ACTIONS:
        fixes.append("FIX: action must be one of the allowed values.")
    if not isinstance(obj.get("client"), str):
        fixes.append("FIX: client must be a string.")
    amt = obj.get("amount")
    if isinstance(amt, bool) or not isinstance(amt, (int, float)) or not math.isfinite(amt):
        fixes.append("FIX: amount must be a finite number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output.strip())
    if set(obj.keys()) != set(exp.keys()):
        errors.append("FAIL: key set differs from expected.")
    for k in exp:
        if k not in obj:
            continue
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if type(ev) is not type(ov) or ev != ov:
                errors.append(f"FAIL: {k} differs.")
        elif isinstance(ev, (int, float)):
            if not isinstance(ov, (int, float)) or isinstance(ov, bool):
                errors.append(f"FAIL: {k} type differs.")
            elif not math.isclose(float(ov), float(ev), rel_tol=0, abs_tol=1e-9):
                errors.append(f"FAIL: {k} value differs.")
        else:
            if type(ov) is not type(ev) or ov != ev:
                errors.append(f"FAIL: {k} differs.")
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
