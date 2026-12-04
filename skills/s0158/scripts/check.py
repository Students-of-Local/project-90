#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"maintained", "incomplete", "noncompliant"}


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
    for key in ("policy_id", "records", "compliant_count"):
        if key not in obj:
            fixes.append(f"FIX: Missing key {key}.")
    recs = obj.get("records")
    if isinstance(recs, list):
        for r in recs:
            if not isinstance(r, dict) or r.get("status") not in STATUSES:
                fixes.append("FIX: Each record needs a status of maintained, incomplete or noncompliant.")
                break
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if obj.get("policy_id") != exp["policy_id"] or type(obj.get("policy_id")) is not str:
        errors.append("FAIL: policy_id differs.")
    if type(obj.get("compliant_count")) is not int or obj.get("compliant_count") != exp["compliant_count"]:
        errors.append("FAIL: compliant_count differs.")
    if obj.get("records") != exp["records"]:
        errors.append("FAIL: records differ.")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case.get("input"), output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
