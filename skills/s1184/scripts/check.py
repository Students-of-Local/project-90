#!/usr/bin/env python3
"""Two-layer checker for s1184."""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

DOC_TYPES = {"damage_claim", "credit_inquiry", "billing_inquiry", "invoice", "service_complaint"}
SUBJECTS = {"damaged_goods", "duplicate_charge", "wrong_amount", "late_delivery", "missing_item"}
KEYS = ["document_type", "reference_number", "recipient", "amount_due", "invoice_date", "response_due_date", "subject"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output one bare JSON object."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be one valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    extra = set(obj) - set(KEYS)
    missing = set(KEYS) - set(obj)
    if extra:
        fixes.append(f"FIX: Remove unexpected keys: {sorted(extra)}.")
    if missing:
        fixes.append(f"FIX: Add missing keys: {sorted(missing)}.")
    if obj.get("document_type") not in DOC_TYPES:
        fixes.append("FIX: document_type must be one of the allowed values.")
    if obj.get("subject") not in SUBJECTS:
        fixes.append("FIX: subject must be one of the allowed values.")
    for k in ("invoice_date", "response_due_date"):
        v = obj.get(k)
        try:
            date.fromisoformat(v)
        except (TypeError, ValueError):
            fixes.append(f"FIX: {k} must be a valid YYYY-MM-DD date.")
    amt = obj.get("amount_due")
    if isinstance(amt, bool) or not isinstance(amt, (int, float)):
        fixes.append("FIX: amount_due must be a plain number.")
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
            if not isinstance(ov, (int, float)) or isinstance(ov, bool):
                errors.append(f"FAIL: {k} must be a number.")
            elif abs(float(ev) - float(ov)) > 1e-6:
                errors.append(f"FAIL: {k} numeric mismatch.")
        elif type(ev) is not type(ov) or ev != ov:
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
