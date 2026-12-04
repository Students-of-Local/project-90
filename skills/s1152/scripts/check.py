#!/usr/bin/env python3
"""Deterministic two-layer checker for skill s1152."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

_KEYS = ["account_holder", "account_type", "opening_deposit_dollars", "entry_status", "filing_location", "related_forms"]
_TYPES = {"checking", "savings", "certificate", "money_market"}
_STATUS = {"complete", "incomplete"}
_LOCATION = {"new_accounts_drawer", "hold_for_review", "archive"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove the markdown code fence; output the bare JSON object."]
    try:
        obj = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return None, ["FIX: Output must be a single valid JSON object with no extra prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Top-level value must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    missing = [k for k in _KEYS if k not in obj]
    extra = [k for k in obj if k not in _KEYS]
    if missing:
        fixes.append(f"FIX: Missing keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected keys: {', '.join(extra)}.")
    if "account_type" in obj and obj["account_type"] not in _TYPES:
        fixes.append("FIX: account_type must be checking, savings, certificate, or money_market.")
    if "entry_status" in obj and obj["entry_status"] not in _STATUS:
        fixes.append("FIX: entry_status must be complete or incomplete.")
    if "filing_location" in obj and obj["filing_location"] not in _LOCATION:
        fixes.append("FIX: filing_location must be new_accounts_drawer, hold_for_review, or archive.")
    dep = obj.get("opening_deposit_dollars")
    if "opening_deposit_dollars" in obj and (type(dep) is not int or dep < 0):
        fixes.append("FIX: opening_deposit_dollars must be a non-negative integer with no commas.")
    if "related_forms" in obj and not isinstance(obj["related_forms"], list):
        fixes.append("FIX: related_forms must be an array.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in _KEYS:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: {k} has wrong JSON type.")
    if obj.get("account_holder") != exp["account_holder"]:
        errors.append("FAIL: account_holder does not match.")
    if obj.get("account_type") != exp["account_type"]:
        errors.append("FAIL: account_type does not match.")
    if obj.get("opening_deposit_dollars") != exp["opening_deposit_dollars"]:
        errors.append("FAIL: opening_deposit_dollars does not match.")
    if obj.get("entry_status") != exp["entry_status"]:
        errors.append("FAIL: entry_status does not match.")
    if obj.get("filing_location") != exp["filing_location"]:
        errors.append("FAIL: filing_location does not match.")
    if obj.get("related_forms") != exp["related_forms"]:
        errors.append("FAIL: related_forms does not match.")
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
