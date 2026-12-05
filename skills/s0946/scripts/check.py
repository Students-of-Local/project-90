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
        fixes.append("FIX: Output is empty.")
        return fixes
    data = _parse(output)
    if not isinstance(data, dict):
        fixes.append("FIX: Output must be a single JSON object.")
        return fixes
    if set(data.keys()) != {"animal", "records"}:
        fixes.append("FIX: Output must have exactly the keys animal and records.")
    if not isinstance(data.get("records"), list):
        fixes.append("FIX: records must be an array.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = _parse(output)
    exp = case["expected"]
    if type(data["animal"]) is not str or data["animal"] != exp["animal"]:
        errors.append("FAIL: animal mismatch.")
    if type(data["records"]) is not list or len(data["records"]) != len(exp["records"]):
        errors.append("FAIL: records length mismatch.")
        return errors
    for got, want in zip(data["records"], exp["records"]):
        if type(got) is not dict or set(got.keys()) != set(want.keys()):
            errors.append("FAIL: record keys mismatch.")
            continue
        for k in ("date", "category", "note"):
            if type(got[k]) is not str or got[k] != want[k]:
                errors.append(f"FAIL: {k} mismatch.")
        if type(got["value"]) not in (int, float) or abs(got["value"] - want["value"]) > 1e-9:
            errors.append("FAIL: value mismatch.")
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
