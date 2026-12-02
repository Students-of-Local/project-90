#!/usr/bin/env python3
"""Two-layer checker for s1318."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    if set(obj.keys()) != {"parts", "total_order_cost"}:
        fixes.append("FIX: Output must have exactly the keys parts and total_order_cost.")
    parts = obj.get("parts")
    if not isinstance(parts, list):
        fixes.append("FIX: parts must be an array.")
    else:
        for i, p in enumerate(parts):
            if not isinstance(p, dict) or set(p.keys()) != {"part_name", "on_hand", "order_needed", "order_quantity"}:
                fixes.append(f"FIX: parts[{i}] must have exactly part_name, on_hand, order_needed, order_quantity.")
    if not isinstance(obj.get("total_order_cost"), (int, float)) or isinstance(obj.get("total_order_cost"), bool):
        fixes.append("FIX: total_order_cost must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got = _parse(output)
    exp = case["expected"]
    if json.dumps(got, sort_keys=True) != json.dumps(exp, sort_keys=True):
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
