#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FIELDS = ["gross_sales", "refunds", "net_revenue", "total_expenses"]


def _parse(output: str) -> dict[str, Any] | None:
    try:
        obj = json.loads(output.strip())
    except (ValueError, TypeError):
        return None
    return obj if isinstance(obj, dict) else None


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty. Return a JSON object with the four fields."]
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output must be a single JSON object and nothing else."]
    for f in FIELDS:
        if f not in obj:
            fixes.append(f"FIX: Missing field '{f}'.")
        elif not _is_num(obj[f]):
            fixes.append(f"FIX: Field '{f}' must be a number, not a string or boolean.")
    extra = set(obj) - set(FIELDS)
    if extra:
        fixes.append(f"FIX: Remove unexpected fields: {sorted(extra)}.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for f in FIELDS:
        e = exp[f]
        a = obj[f]
        if not _is_num(a) or abs(float(a) - float(e)) > 0.005:
            errors.append(f"FAIL: '{f}' expected {e}, got {a}.")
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
