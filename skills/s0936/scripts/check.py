#!/usr/bin/env python3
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
    if not output.strip():
        return ["FIX: Output is empty."]
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be one JSON object with no extra text."]
    for key in ("worker", "total_hours", "overtime_hours", "items"):
        if key not in data:
            fixes.append(f"FIX: Missing key {key}.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    data = _parse(output)
    if data.get("worker") != exp["worker"]:
        errors.append("FAIL: worker mismatch.")
    if not isinstance(data.get("total_hours"), (int, float)) or abs(data["total_hours"] - exp["total_hours"]) > 1e-6:
        errors.append("FAIL: total_hours mismatch.")
    if not isinstance(data.get("overtime_hours"), (int, float)) or abs(data["overtime_hours"] - exp["overtime_hours"]) > 1e-6:
        errors.append("FAIL: overtime_hours mismatch.")
    if data.get("items") != exp["items"]:
        errors.append("FAIL: items mismatch.")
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
