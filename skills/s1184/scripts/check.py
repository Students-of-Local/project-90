#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FIELDS = ["document_type", "customer", "reference_number", "amount_due", "amount_disputed", "action_date", "priority"]
DOC_TYPES = {"damage_claim", "credit_inquiry", "billing_inquiry", "invoice", "service_complaint"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for key in FIELDS:
        if key not in obj:
            fixes.append(f"FIX: Missing field {key}.")
    extra = set(obj) - set(FIELDS)
    if extra:
        fixes.append(f"FIX: Remove undeclared keys {sorted(extra)}.")
    if obj.get("document_type") not in DOC_TYPES:
        fixes.append("FIX: document_type must be one of the allowed kinds.")
    if obj.get("priority") not in ("routine", "urgent"):
        fixes.append("FIX: priority must be routine or urgent.")
    for key in ("amount_due", "amount_disputed"):
        v = obj.get(key)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            fixes.append(f"FIX: {key} must be a JSON number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for key in FIELDS:
        e, g = exp[key], obj[key]
        if isinstance(e, bool) or isinstance(g, bool):
            if type(e) is not type(g) or e != g:
                errors.append(f"FAIL: {key} mismatch.")
        elif isinstance(e, (int, float)):
            if not isinstance(g, (int, float)) or abs(float(g) - float(e)) > 1e-9:
                errors.append(f"FAIL: {key} mismatch.")
        elif g != e:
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
    issues = check_runtime(case["input"], output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
