#!/usr/bin/env python3
"""Deterministic two-layer checker for skill s1056."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CODES = {"6100", "6200", "6300", "6400"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != {"document_id", "coded_lines"}:
        fixes.append("FIX: Output must have exactly the keys document_id and coded_lines.")
    if not isinstance(obj.get("coded_lines"), list):
        fixes.append("FIX: coded_lines must be an array.")
    else:
        for i, row in enumerate(obj["coded_lines"]):
            if not isinstance(row, dict):
                fixes.append(f"FIX: coded_lines[{i}] must be an object.")
                continue
            if row.get("account_code") not in CODES:
                fixes.append(f"FIX: coded_lines[{i}].account_code must be one of 6100, 6200, 6300, 6400.")
            if not isinstance(row.get("amount"), int) or isinstance(row.get("amount"), bool):
                fixes.append(f"FIX: coded_lines[{i}].amount must be an integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj["document_id"]) is not str or obj["document_id"] != exp["document_id"]:
        errors.append("FAIL: document_id mismatch.")
    if len(obj["coded_lines"]) != len(exp["coded_lines"]):
        errors.append("FAIL: wrong number of coded lines.")
    else:
        for i, (got, want) in enumerate(zip(obj["coded_lines"], exp["coded_lines"])):
            if type(got["description"]) is not str or got["description"] != want["description"]:
                errors.append(f"FAIL: coded_lines[{i}].description mismatch.")
            if type(got["account_code"]) is not str or got["account_code"] != want["account_code"]:
                errors.append(f"FAIL: coded_lines[{i}].account_code mismatch.")
            if type(got["amount"]) is not int or got["amount"] != want["amount"]:
                errors.append(f"FAIL: coded_lines[{i}].amount mismatch.")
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
