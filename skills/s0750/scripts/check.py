#!/usr/bin/env python3
"""Deterministic checker for s0750: transcript spelling corrections."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be a single JSON object."]
    if set(data.keys()) != {"error_count", "corrections"}:
        fixes.append("FIX: Output must have exactly the keys error_count and corrections.")
    if not isinstance(data.get("error_count"), int) or isinstance(data.get("error_count"), bool):
        fixes.append("FIX: error_count must be an integer.")
    corr = data.get("corrections")
    if not isinstance(corr, list):
        fixes.append("FIX: corrections must be an array.")
    elif isinstance(data.get("error_count"), int) and data["error_count"] != len(corr):
        fixes.append("FIX: error_count must equal the number of corrections.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = _parse(output)
    exp = case["expected"]
    if type(data["error_count"]) is not type(exp["error_count"]) or data["error_count"] != exp["error_count"]:
        errors.append("FAIL: error_count does not match expected.")
    if data["corrections"] != exp["corrections"]:
        errors.append("FAIL: corrections do not match expected.")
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
