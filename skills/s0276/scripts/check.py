#!/usr/bin/env python3
"""Two-layer checker for the s0276 family."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

READY_VALUES = ("ready", "not_ready")


def _parse(output: str) -> dict[str, Any] | None:
    try:
        obj = json.loads(output.strip())
    except (ValueError, TypeError):
        return None
    return obj if isinstance(obj, dict) else None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output must be a single JSON object."]
    expected_keys = {"modification", "total_tests", "passed", "failed", "ready"}
    if set(obj.keys()) != expected_keys:
        fixes.append("FIX: Output must contain exactly the keys modification, total_tests, passed, failed, ready.")
    if obj.get("ready") not in READY_VALUES:
        fixes.append("FIX: ready must be \"ready\" or \"not_ready\".")
    for key in ("total_tests", "passed", "failed"):
        v = obj.get(key)
        if type(v) is not int:
            fixes.append(f"FIX: {key} must be a plain integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for key in ("modification", "total_tests", "passed", "failed", "ready"):
        ev = exp[key]
        av = obj.get(key)
        if type(av) is not type(ev):
            errors.append(f"FAIL: {key} has wrong type.")
        elif av != ev:
            errors.append(f"FAIL: {key} expected {ev!r} got {av!r}.")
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
