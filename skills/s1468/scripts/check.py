#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        fixes.append("FIX: Output must be one JSON object with no fences or prose.")
        return fixes
    for key in ["driver", "vehicle", "period_start", "period_end", "on_duty_hours", "driving_hours", "service_log"]:
        if key not in obj:
            fixes.append(f"FIX: Missing key {key}.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if set(obj.keys()) != set(exp.keys()):
        errors.append("FAIL: key set differs.")
        return errors
    for k in exp:
        if k in ("on_duty_hours", "driving_hours"):
            ev, ov = exp[k], obj[k]
            if not isinstance(ov, (int, float)) or isinstance(ov, bool):
                errors.append(f"FAIL: {k} must be a number.")
            elif abs(float(ov) - float(ev)) > 0.005:
                errors.append(f"FAIL: {k} differs.")
        elif type(obj[k]) is not type(exp[k]) or obj[k] != exp[k]:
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
