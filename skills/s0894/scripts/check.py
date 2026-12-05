#!/usr/bin/env python3
"""Two-layer checker for s0894: validate known intelligence against other sources."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"validated", "partially_validated", "contradicted", "unverified"}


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
    keys = {"report_id", "overall_status", "validated_claims", "contradicted_claims", "unverified_claims"}
    if set(obj.keys()) != keys:
        fixes.append("FIX: Output must contain exactly the keys report_id, overall_status, validated_claims, contradicted_claims, unverified_claims.")
    if obj.get("overall_status") not in STATUSES:
        fixes.append("FIX: overall_status must be one of validated, partially_validated, contradicted, unverified.")
    for k in ("validated_claims", "contradicted_claims", "unverified_claims"):
        v = obj.get(k)
        if type(v) is not int or v < 0:
            fixes.append(f"FIX: {k} must be a non-negative integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for key in ("report_id", "overall_status", "validated_claims", "contradicted_claims", "unverified_claims"):
        ev = exp[key]
        ov = obj[key]
        if type(ov) is not type(ev):
            errors.append(f"FAIL: {key} has wrong type.")
        elif isinstance(ev, float):
            if abs(ov - ev) > 1e-9:
                errors.append(f"FAIL: {key} mismatch.")
        elif ov != ev:
            errors.append(f"FAIL: {key} mismatch.")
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
