#!/usr/bin/env python3
"""Deterministic checker for s0167: duty and tariff payments."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> tuple[Any, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output raw JSON only."]
    try:
        return json.loads(text), []
    except json.JSONDecodeError as e:
        return None, [f"FIX: Output is not valid JSON ({e.msg})."]


def _num_eq(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) < 0.005


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    for k in ("lines", "total_duty", "total_tariff", "total_owed"):
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    if fixes:
        return fixes
    if not isinstance(obj["lines"], list):
        fixes.append("FIX: 'lines' must be an array.")
    for k in ("total_duty", "total_tariff", "total_owed"):
        if isinstance(obj[k], bool) or not isinstance(obj[k], (int, float)):
            fixes.append(f"FIX: '{k}' must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errs = check_runtime(case["input"], output)
    if errs:
        return errs
    obj = json.loads(output.strip())
    exp = case["expected"]
    if set(obj.keys()) != set(exp.keys()):
        return ["FAIL: Top-level keys differ from expected."]
    if len(obj["lines"]) != len(exp["lines"]):
        return ["FAIL: Number of lines differs."]
    for got, want in zip(obj["lines"], exp["lines"]):
        if set(got.keys()) != set(want.keys()):
            return ["FAIL: Line keys differ."]
        if got["description"] != want["description"]:
            return ["FAIL: Description differs."]
        for k in ("duty_amount", "tariff_amount", "line_total"):
            if not _num_eq(got[k], want[k]):
                return [f"FAIL: {k} differs."]
    for k in ("total_duty", "total_tariff", "total_owed"):
        if not _num_eq(obj[k], exp[k]):
            return [f"FAIL: {k} differs."]
    return []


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
