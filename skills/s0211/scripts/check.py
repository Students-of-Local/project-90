#!/usr/bin/env python3
"""Deterministic checker for s0211."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["report_id", "claim_count", "total_paid", "status"]


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    if sorted(obj.keys()) != sorted(KEYS):
        fixes.append("FIX: Output must contain exactly the keys report_id, claim_count, total_paid, status.")
    if not isinstance(obj.get("claim_count"), int) or isinstance(obj.get("claim_count"), bool):
        fixes.append("FIX: claim_count must be an integer.")
    if not isinstance(obj.get("total_paid"), (int, float)) or isinstance(obj.get("total_paid"), bool):
        fixes.append("FIX: total_paid must be a number.")
    if obj.get("status") not in ("submitted", "pending"):
        fixes.append("FIX: status must be submitted or pending.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if obj.get("report_id") != exp["report_id"]:
        errors.append("FAIL: report_id mismatch.")
    if obj.get("claim_count") != exp["claim_count"] or type(obj.get("claim_count")) is not int:
        errors.append("FAIL: claim_count mismatch.")
    if type(obj.get("total_paid")) not in (int, float) or abs(float(obj.get("total_paid")) - float(exp["total_paid"])) > 0.001:
        errors.append("FAIL: total_paid mismatch.")
    if obj.get("status") != exp["status"]:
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
