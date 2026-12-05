#!/usr/bin/env python3
"""Two-layer checker for s0894."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"corroborated", "contradicted", "unverifiable"}
OVERALL = {"validated", "partially_validated", "not_validated"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg}). Reply with one JSON object only."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for key in ("report_id", "claims", "overall_status"):
        if key not in obj:
            fixes.append(f"FIX: Missing key `{key}`.")
    if obj.get("overall_status") not in OVERALL:
        fixes.append("FIX: overall_status must be validated, partially_validated, or not_validated.")
    claims = obj.get("claims")
    if not isinstance(claims, list):
        fixes.append("FIX: claims must be an array.")
        return fixes
    for i, c in enumerate(claims):
        if not isinstance(c, dict):
            fixes.append(f"FIX: claims[{i}] must be an object.")
            continue
        if c.get("status") not in STATUSES:
            fixes.append(f"FIX: claims[{i}].status must be corroborated, contradicted, or unverifiable.")
        for k in ("supporting_source_count", "contradicting_source_count"):
            v = c.get(k)
            if not isinstance(v, int) or isinstance(v, bool) or v < 0:
                fixes.append(f"FIX: claims[{i}].{k} must be a non-negative integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj.get("report_id") != exp["report_id"]:
        errors.append("FAIL: report_id differs.")
    if obj.get("overall_status") != exp["overall_status"]:
        errors.append("FAIL: overall_status differs.")
    if obj.get("claims") != exp["claims"]:
        errors.append("FAIL: claims differ from expected.")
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
