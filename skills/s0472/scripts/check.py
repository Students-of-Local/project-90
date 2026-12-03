#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _num_ok(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) <= 1e-6


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        fixes.append("FIX: Output is empty.")
        return fixes
    try:
        json.loads(output)
    except ValueError:
        fixes.append("FIX: Output must be a single JSON object.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got = json.loads(output)
    exp = case["expected"]
    if not isinstance(got, dict) or set(got) != set(exp):
        return ["FAIL: keys do not match expected"]
    if got["report_title"] != exp["report_title"]:
        errors.append("FAIL: report_title differs")
    if type(got["sample_count"]) is not int or got["sample_count"] != exp["sample_count"]:
        errors.append("FAIL: sample_count differs")
    if not _num_ok(got["mean"], exp["mean"]):
        errors.append("FAIL: mean differs")
    gc, ec = got["chart"], exp["chart"]
    if gc.get("chart_type") != ec["chart_type"]:
        errors.append("FAIL: chart_type differs")
    if gc.get("labels") != ec["labels"]:
        errors.append("FAIL: labels differ")
    if len(gc.get("values", [])) != len(ec["values"]) or not all(
        _num_ok(a, b) for a, b in zip(gc["values"], ec["values"])
    ):
        errors.append("FAIL: values differ")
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
