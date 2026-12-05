#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["payee", "amount", "memo", "due_date"]


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    if set(obj) - set(KEYS):
        fixes.append("FIX: Remove keys other than payee, amount, memo, due_date.")
    if "amount" in obj and (not isinstance(obj["amount"], (int, float)) or isinstance(obj["amount"], bool)):
        fixes.append("FIX: amount must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        if k == "amount":
            if not isinstance(obj[k], (int, float)) or isinstance(obj[k], bool):
                errors.append("FAIL: amount type")
            elif abs(float(obj[k]) - float(exp[k])) >= 0.005:
                errors.append("FAIL: amount value")
        else:
            if type(obj[k]) is not str or obj[k] != exp[k]:
                errors.append(f"FAIL: {k}")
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
