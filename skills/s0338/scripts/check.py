#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["project", "schedule_variance_days", "budget_variance", "cost_control_status"]
STATUSES = {"within_budget", "over_budget", "under_budget"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object with no extra text."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys project, schedule_variance_days, budget_variance, cost_control_status.")
    if obj.get("cost_control_status") not in STATUSES:
        fixes.append("FIX: cost_control_status must be one of within_budget, over_budget, under_budget.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if type(ev) is not type(ov) or ev != ov:
                errors.append(f"FAIL: {k} mismatch (type or value).")
        elif isinstance(ev, (int, float)):
            if not isinstance(ov, (int, float)) or isinstance(ov, bool):
                errors.append(f"FAIL: {k} must be a number.")
            elif k == "schedule_variance_days":
                if type(ov) is not int or ov != ev:
                    errors.append(f"FAIL: {k} must be integer {ev}.")
            else:
                if abs(float(ov) - float(ev)) > 0.005:
                    errors.append(f"FAIL: {k} expected {ev}, got {ov}.")
        elif isinstance(ev, str):
            if not isinstance(ov, str) or ov != ev:
                errors.append(f"FAIL: {k} expected {ev!r}.")
        else:
            if ov != ev:
                errors.append(f"FAIL: {k} mismatch.")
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
