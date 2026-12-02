#!/usr/bin/env python3
"""Two-layer checker for s0126."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc}). Return one JSON object only."


def _is_int(v: Any) -> bool:
    return type(v) is int


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    expected_keys = {"institution", "total_assets", "total_liabilities", "loan_review"}
    if set(obj.keys()) != expected_keys:
        fixes.append(f"FIX: Keys must be exactly {sorted(expected_keys)}.")
    if not isinstance(obj.get("institution"), str):
        fixes.append("FIX: institution must be a string.")
    if not _is_int(obj.get("total_assets")):
        fixes.append("FIX: total_assets must be an integer.")
    if not _is_int(obj.get("total_liabilities")):
        fixes.append("FIX: total_liabilities must be an integer.")
    lr = obj.get("loan_review")
    if not isinstance(lr, list):
        fixes.append("FIX: loan_review must be an array.")
    else:
        for i, item in enumerate(lr):
            if not isinstance(item, dict) or set(item.keys()) != {"loan_id", "documentation"}:
                fixes.append(f"FIX: loan_review[{i}] must have exactly loan_id and documentation.")
                continue
            if not isinstance(item["loan_id"], str):
                fixes.append(f"FIX: loan_review[{i}].loan_id must be a string.")
            if item["documentation"] not in ("complete", "incomplete"):
                fixes.append(f"FIX: loan_review[{i}].documentation must be complete or incomplete.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj["institution"]) is not str or obj["institution"] != exp["institution"]:
        errors.append("FAIL: institution mismatch.")
    if type(obj["total_assets"]) is not int or obj["total_assets"] != exp["total_assets"]:
        errors.append("FAIL: total_assets mismatch.")
    if type(obj["total_liabilities"]) is not int or obj["total_liabilities"] != exp["total_liabilities"]:
        errors.append("FAIL: total_liabilities mismatch.")
    if obj["loan_review"] != exp["loan_review"]:
        errors.append("FAIL: loan_review mismatch.")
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
