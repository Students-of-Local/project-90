#!/usr/bin/env python3
"""Checker for s0894."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VALID_STATUS = {"confirmed", "contradicted", "unverified"}
VALID_OVERALL = {"validated", "partially_validated", "not_validated"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc}). Return one JSON object only."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    if not isinstance(obj.get("report_id"), str):
        fixes.append("FIX: report_id must be a string.")
    if obj.get("overall_status") not in VALID_OVERALL:
        fixes.append("FIX: overall_status must be validated, partially_validated, or not_validated.")
    claims = obj.get("claims")
    if not isinstance(claims, list):
        fixes.append("FIX: claims must be an array.")
    else:
        for i, c in enumerate(claims):
            if not isinstance(c, dict):
                fixes.append(f"FIX: claims[{i}] must be an object.")
                continue
            if c.get("status") not in VALID_STATUS:
                fixes.append(f"FIX: claims[{i}].status must be confirmed, contradicted, or unverified.")
            cs = c.get("corroborating_sources")
            if type(cs) is not int or cs < 0:
                fixes.append(f"FIX: claims[{i}].corroborating_sources must be a non-negative integer.")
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
    got = obj.get("claims", [])
    want = exp["claims"]
    if len(got) != len(want):
        errors.append("FAIL: claim count differs.")
    else:
        for g, w in zip(got, want):
            if g.get("claim_id") != w["claim_id"]:
                errors.append("FAIL: claim_id differs.")
            if g.get("status") != w["status"]:
                errors.append(f"FAIL: status for {w['claim_id']} differs.")
            if type(g.get("corroborating_sources")) is not int or g.get("corroborating_sources") != w["corroborating_sources"]:
                errors.append(f"FAIL: corroborating_sources for {w['claim_id']} differs.")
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
