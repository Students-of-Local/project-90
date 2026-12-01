#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be a single JSON object with no fences or prose."]
    if set(data.keys()) != {"client_code", "objectives"}:
        fixes.append("FIX: Top-level keys must be exactly client_code and objectives.")
    if not isinstance(data.get("objectives"), list):
        fixes.append("FIX: objectives must be an array.")
    for o in data.get("objectives", []) if isinstance(data.get("objectives"), list) else []:
        if not isinstance(o, dict) or set(o.keys()) != {"name", "percent_accuracy", "status"}:
            fixes.append("FIX: Each objective needs exactly name, percent_accuracy, status.")
            continue
        if type(o["percent_accuracy"]) not in (int, float):
            fixes.append("FIX: percent_accuracy must be a number.")
        if o["status"] not in ("met", "progressing", "not_met"):
            fixes.append("FIX: status must be met, progressing, or not_met.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got = _parse(output)
    exp = case["expected"]
    if got.get("client_code") != exp["client_code"]:
        errors.append("FAIL: client_code mismatch.")
    if len(got["objectives"]) != len(exp["objectives"]):
        errors.append("FAIL: objective count mismatch.")
        return errors
    for g, e in zip(got["objectives"], exp["objectives"]):
        if g["name"] != e["name"]:
            errors.append("FAIL: objective name mismatch.")
        if type(g["percent_accuracy"]) not in (int, float) or abs(g["percent_accuracy"] - e["percent_accuracy"]) > 0.04:
            errors.append("FAIL: percent_accuracy mismatch.")
        if g["status"] != e["status"]:
            errors.append("FAIL: status mismatch.")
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
