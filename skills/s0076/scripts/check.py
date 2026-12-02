#!/usr/bin/env python3
"""Deterministic two-layer checker for s0076 permit application summary."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

PROJECT_TYPES = {"demolition", "cleanup", "remediation", "construction"}
PERMIT_TYPES = {"demolition", "cleanup", "remediation", "construction", "air_quality", "stormwater"}
KEYS = ["site_name", "project_type", "permits", "total_fee_dollars", "submission_deadline"]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({e}). Return only one JSON object."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    if output.lstrip().startswith("```"):
        fixes.append("FIX: Remove markdown code fences.")
    obj, err = _parse(output)
    if err:
        return fixes + [err]
    if not isinstance(obj, dict):
        return fixes + ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != set(KEYS):
        fixes.append(f"FIX: Keys must be exactly {KEYS}.")
    if obj.get("project_type") not in PROJECT_TYPES:
        fixes.append("FIX: project_type must be one of demolition, cleanup, remediation, construction.")
    permits = obj.get("permits")
    if not isinstance(permits, list):
        fixes.append("FIX: permits must be an array.")
    else:
        for p in permits:
            if not isinstance(p, dict) or p.get("permit_type") not in PERMIT_TYPES:
                fixes.append("FIX: each permit needs a valid permit_type.")
                break
    if not isinstance(obj.get("submission_deadline"), str) or not DATE_RE.match(obj["submission_deadline"]):
        fixes.append("FIX: submission_deadline must be YYYY-MM-DD.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj["site_name"]) is not str or obj["site_name"] != exp["site_name"]:
        errors.append("FAIL: site_name mismatch.")
    if type(obj["project_type"]) is not str or obj["project_type"] != exp["project_type"]:
        errors.append("FAIL: project_type mismatch.")
    if obj["permits"] != exp["permits"]:
        errors.append("FAIL: permits mismatch.")
    t = obj["total_fee_dollars"]
    if type(t) not in (int, float) or abs(t - exp["total_fee_dollars"]) > 1e-9:
        errors.append("FAIL: total_fee_dollars mismatch.")
    if type(obj["submission_deadline"]) is not str or obj["submission_deadline"] != exp["submission_deadline"]:
        errors.append("FAIL: submission_deadline mismatch.")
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
