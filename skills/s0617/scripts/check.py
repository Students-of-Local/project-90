#!/usr/bin/env python3
"""Two-layer checker for s0617."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["period", "circulation", "materials", "equipment"]


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as e:
        return None, f"FIX: Output is not valid JSON ({e}). Return one JSON object only."


def _is_int(v: Any) -> bool:
    return type(v) is int


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if type(obj) is not dict or list(obj.keys()) != KEYS:
        fixes.append("FIX: Top-level keys must be exactly period, circulation, materials, equipment in that order.")
        return fixes
    if type(obj["period"]) is not str:
        fixes.append("FIX: period must be a string.")
    for group, sub in [("circulation", ["checkouts", "returns"]),
                       ("materials", ["added", "withdrawn"]),
                       ("equipment", ["on_loan", "available"])]:
        g = obj[group]
        if type(g) is not dict or list(g.keys()) != sub:
            fixes.append(f"FIX: {group} must have exactly keys {sub} in that order.")
            continue
        for k in sub:
            if not _is_int(g[k]) or g[k] < 0:
                fixes.append(f"FIX: {group}.{k} must be a non-negative integer, not a string or float.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if obj != exp:
        errors.append("FAIL: Output differs from expected record.")
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: type mismatch on {k}.")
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
