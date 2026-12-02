#!/usr/bin/env python3
"""Deterministic two-layer checker for skill s0882."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["applicant_name", "license_type", "decision", "document_number", "fee_balance_dollars"]
LICENSE_TYPES = {"fishing", "hunting", "combined"}
DECISIONS = {"issue", "deny"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output must be a single JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    extra = set(obj) - set(KEYS)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    if obj.get("license_type") not in LICENSE_TYPES:
        fixes.append("FIX: license_type must be fishing, hunting, or combined.")
    if obj.get("decision") not in DECISIONS:
        fixes.append("FIX: decision must be issue or deny.")
    fee = obj.get("fee_balance_dollars")
    if isinstance(fee, bool) or not isinstance(fee, (int, float)):
        fixes.append("FIX: fee_balance_dollars must be a number.")
    if not isinstance(obj.get("applicant_name"), str):
        fixes.append("FIX: applicant_name must be a string.")
    if not isinstance(obj.get("document_number"), str):
        fixes.append("FIX: document_number must be a string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if type(ev) is not type(ov) or ev != ov:
                errors.append(f"FAIL: {k} mismatch.")
        elif isinstance(ev, (int, float)):
            if not isinstance(ov, (int, float)) or abs(float(ov) - float(ev)) > 0.005:
                errors.append(f"FAIL: {k} mismatch.")
        else:
            if type(ev) is not type(ov) or ev != ov:
                errors.append(f"FAIL: {k} mismatch.")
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
