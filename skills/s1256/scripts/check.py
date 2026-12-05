#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        fixes.append("FIX: Output is empty.")
        return fixes
    try:
        data = json.loads(output)
    except Exception:
        fixes.append("FIX: Output must be a single JSON object.")
        return fixes
    if not isinstance(data, dict):
        fixes.append("FIX: Output must be a JSON object.")
        return fixes
    for key in ("open_count", "overdue_count"):
        v = data.get(key)
        if not isinstance(v, int) or isinstance(v, bool) or v < 0:
            fixes.append(f"FIX: {key} must be a non-negative integer.")
    items = data.get("items")
    if not isinstance(items, list):
        fixes.append("FIX: items must be an array.")
    else:
        for i, it in enumerate(items):
            if not isinstance(it, dict):
                fixes.append(f"FIX: items[{i}] must be an object.")
                continue
            if it.get("overdue") not in ("yes", "no"):
                fixes.append(f"FIX: items[{i}].overdue must be \"yes\" or \"no\".")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = json.loads(output)
    if got != exp:
        errors.append("FAIL: output does not match expected answer.")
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
