#!/usr/bin/env python3
"""Two-layer checker for s0958."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CATS = ("purchases", "sales", "requisitions")


def _num_eq(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) < 0.005


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    try:
        obj = json.loads(output)
    except Exception:
        return ["FIX: Output must be a single JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for c in CATS:
        v = obj.get(c)
        if not isinstance(v, dict) or "count" not in v or "total" not in v:
            fixes.append(f"FIX: Field {c} must have count and total.")
            continue
        if not isinstance(v["count"], int) or isinstance(v["count"], bool):
            fixes.append(f"FIX: {c}.count must be an integer.")
        if isinstance(v["total"], bool) or not isinstance(v["total"], (int, float)):
            fixes.append(f"FIX: {c}.total must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if set(obj.keys()) != set(exp.keys()):
        errors.append("FAIL: key set differs.")
    if obj.get("store") != exp.get("store") or type(obj.get("store")) is not str:
        errors.append("FAIL: store differs.")
    for c in CATS:
        got, want = obj.get(c, {}), exp.get(c, {})
        if not isinstance(got, dict) or set(got.keys()) != {"count", "total"}:
            errors.append(f"FAIL: {c} keys differ.")
            continue
        if type(got["count"]) is not int or got["count"] != want["count"]:
            errors.append(f"FAIL: {c}.count differs.")
        if not _num_eq(got["total"], want["total"]):
            errors.append(f"FAIL: {c}.total differs.")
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
