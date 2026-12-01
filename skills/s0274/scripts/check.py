#!/usr/bin/env python3
"""Two-layer checker for skill s0274."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TOL_DIGITS = 2


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg}). Return only one JSON object."]


def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    for key in ("organized", "inaccuracies", "weighted_total"):
        if key not in obj:
            fixes.append(f"FIX: Missing required key '{key}'.")
    if fixes:
        return fixes
    if not isinstance(obj["organized"], list):
        fixes.append("FIX: 'organized' must be an array.")
    if not isinstance(obj["inaccuracies"], list) or not all(isinstance(s, str) for s in obj["inaccuracies"]):
        fixes.append("FIX: 'inaccuracies' must be an array of strings.")
    if not _is_num(obj["weighted_total"]):
        fixes.append("FIX: 'weighted_total' must be a JSON number, not a string.")
    if isinstance(obj["organized"], list):
        for i, rec in enumerate(obj["organized"]):
            if not isinstance(rec, dict):
                fixes.append(f"FIX: organized[{i}] must be an object.")
                continue
            for k in ("id", "value", "weight", "adjusted"):
                if k not in rec:
                    fixes.append(f"FIX: organized[{i}] missing '{k}'.")
            if "id" in rec and not isinstance(rec["id"], str):
                fixes.append(f"FIX: organized[{i}].id must be a string.")
            for k in ("value", "weight", "adjusted"):
                if k in rec and not _is_num(rec[k]):
                    fixes.append(f"FIX: organized[{i}].{k} must be a number.")
    return fixes


def _close(a: float, b: float) -> bool:
    tol = 0.5 * 10 ** (-TOL_DIGITS)
    return math.isclose(a, b, rel_tol=0, abs_tol=tol * 0.5)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj["organized"]) is not list:
        errors.append("FAIL: organized type mismatch")
    if len(obj["organized"]) != len(exp["organized"]):
        errors.append("FAIL: organized length differs from expected")
    else:
        for got, want in zip(obj["organized"], exp["organized"]):
            if got.get("id") != want["id"]:
                errors.append(f"FAIL: id {got.get('id')!r} != {want['id']!r}")
            for k in ("value", "weight", "adjusted"):
                if type(got.get(k)) is not type(want[k]) or not _close(float(got[k]), float(want[k])):
                    errors.append(f"FAIL: {k} differs for id {want['id']}")
    if sorted(obj["inaccuracies"]) != sorted(exp["inaccuracies"]):
        errors.append("FAIL: inaccuracies differ from expected")
    if type(obj["weighted_total"]) is not type(exp["weighted_total"]) or not _close(float(obj["weighted_total"]), float(exp["weighted_total"])):
        errors.append("FAIL: weighted_total differs from expected")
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
