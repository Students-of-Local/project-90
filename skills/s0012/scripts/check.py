#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CATEGORIES = {"authorized_within_budget", "authorized_over_budget", "unauthorized"}
KEYS = ["category", "expenditure", "amount", "remaining_budget"]


def _parse(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    try:
        data = json.loads(output.strip())
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single JSON object with no fences or prose."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be a JSON object."]
    issues = []
    if set(data.keys()) != set(KEYS):
        issues.append("FIX: Output must have exactly the keys category, expenditure, amount, remaining_budget.")
    return data, issues


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, issues = _parse(output)
    if data is None:
        return issues
    if data.get("category") not in CATEGORIES:
        issues.append("FIX: category must be one of authorized_within_budget, authorized_over_budget, unauthorized.")
    if not isinstance(data.get("expenditure"), str):
        issues.append("FIX: expenditure must be a string.")
    for k in ("amount", "remaining_budget"):
        v = data.get(k)
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            issues.append(f"FIX: {k} must be a number.")
    return issues


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        ev = exp[k]
        gv = data[k]
        if isinstance(ev, str):
            if type(gv) is not str or gv != ev:
                errors.append(f"FAIL: {k} mismatch.")
        else:
            if type(gv) not in (int, float) or abs(float(gv) - float(ev)) > 0.005:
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
