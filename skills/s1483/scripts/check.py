#!/usr/bin/env python3
"""Deterministic checker for s1483: compartment load weight totals."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = ("within_limit", "over_limit")


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict) or set(obj) != {"aircraft", "compartments"}:
        fixes.append("FIX: Top-level object must have exactly keys aircraft and compartments.")
        return fixes
    if not isinstance(obj["aircraft"], str):
        fixes.append("FIX: aircraft must be a string.")
    comps = obj["compartments"]
    if not isinstance(comps, list):
        fixes.append("FIX: compartments must be an array.")
        return fixes
    for i, c in enumerate(comps):
        if not isinstance(c, dict) or set(c) != {"name", "total_kg", "status"}:
            fixes.append(f"FIX: compartments[{i}] must have exactly keys name, total_kg, status.")
            continue
        if not isinstance(c["name"], str):
            fixes.append(f"FIX: compartments[{i}].name must be a string.")
        if isinstance(c["total_kg"], bool) or not isinstance(c["total_kg"], (int, float)):
            fixes.append(f"FIX: compartments[{i}].total_kg must be a number.")
        if c["status"] not in STATUSES:
            fixes.append(f"FIX: compartments[{i}].status must be within_limit or over_limit.")
    return fixes


def _same_num(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    tol = max(abs(float(b)), 1.0) * 1e-6
    return abs(float(a) - float(b)) <= tol


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = json.loads(output)
    if got["aircraft"] != exp["aircraft"]:
        errors.append(f"FAIL: aircraft {got['aircraft']!r} != {exp['aircraft']!r}")
    if len(got["compartments"]) != len(exp["compartments"]):
        errors.append("FAIL: wrong number of compartments")
        return errors
    for i, (g, e) in enumerate(zip(got["compartments"], exp["compartments"])):
        if g["name"] != e["name"]:
            errors.append(f"FAIL: compartments[{i}].name mismatch")
        if not _same_num(g["total_kg"], e["total_kg"]):
            errors.append(f"FAIL: compartments[{i}].total_kg {g['total_kg']} != {e['total_kg']}")
        if g["status"] != e["status"]:
            errors.append(f"FAIL: compartments[{i}].status {g['status']} != {e['status']}")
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
