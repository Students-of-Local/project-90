#!/usr/bin/env python3
"""Two-layer checker for s0512."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["need", "database", "coverage", "access", "resolution_m"]
COVERAGE = {"national", "regional", "local", "global"}
ACCESS = {"open", "licensed", "request"}


def _parse(output: str) -> dict | None:
    try:
        obj = json.loads(output)
    except Exception:
        return None
    return obj if isinstance(obj, dict) else None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output must be a single JSON object."]
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys need, database, coverage, access, resolution_m.")
    if obj.get("coverage") not in COVERAGE:
        fixes.append("FIX: coverage must be one of national, regional, local, global.")
    if obj.get("access") not in ACCESS:
        fixes.append("FIX: access must be one of open, licensed, request.")
    r = obj.get("resolution_m")
    if type(r) is not int or r < 1:
        fixes.append("FIX: resolution_m must be a positive integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj = _parse(output)
    exp = case.get("expected")
    if obj is None or not isinstance(exp, dict):
        return errors or ["FAIL: unparseable output or missing expected"]
    for k in KEYS:
        if k not in obj or k not in exp:
            errors.append(f"FAIL: missing field {k}")
            continue
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} type mismatch")
        elif ev != ov:
            errors.append(f"FAIL: {k} differs from expected")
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
