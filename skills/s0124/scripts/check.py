#!/usr/bin/env python3
"""Two-layer checker for s0124 (accounting method compliance finding)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ["taxpayer", "receipts_test", "required_method", "method_appropriate", "issue", "finding"]
ENUMS = {
    "receipts_test": ["at_or_under_limit", "over_limit"],
    "required_method": ["accrual_required", "any_method_allowed"],
    "method_appropriate": ["appropriate", "not_appropriate"],
    "issue": ["none", "method_not_permitted", "unapproved_change", "books_differ"],
    "finding": ["compliant", "noncompliant"],
}


def _parse(output: Any):
    """Return (obj, error). Accepts one JSON object, optionally inside a single fence."""
    if not isinstance(output, str):
        return None, "FIX: Output must be text containing one JSON object."
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty. Write the JSON object."
    m = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        obj = json.loads(text)
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with only one JSON object, nothing before or after it."
    if not isinstance(obj, dict):
        return None, "FIX: Output must be a JSON object with keys " + ", ".join(KEYS) + "."
    return obj, None


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except Exception:
        return str(case_input)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Remove unknown key '{k}'.")
    if fixes:
        return fixes
    for k in KEYS:
        if not isinstance(obj[k], str):
            fixes.append(f"FIX: Value of '{k}' must be a string in double quotes.")
    if fixes:
        return fixes
    for k, allowed in ENUMS.items():
        if obj[k] not in allowed:
            fixes.append(f"FIX: '{k}' must be exactly one of: {', '.join(allowed)}.")
    text = _input_text(case_input)
    if obj["taxpayer"] not in text or not obj["taxpayer"].strip():
        fixes.append("FIX: 'taxpayer' must be the taxpayer name copied exactly as written in the input.")
    if fixes:
        return fixes
    # internal consistency
    if obj["method_appropriate"] == "not_appropriate" and obj["required_method"] != "accrual_required":
        fixes.append("FIX: method_appropriate can be not_appropriate only when required_method is accrual_required.")
    if obj["method_appropriate"] == "not_appropriate" and obj["issue"] != "method_not_permitted":
        fixes.append("FIX: when method_appropriate is not_appropriate, issue must be method_not_permitted.")
    if obj["issue"] == "method_not_permitted" and obj["method_appropriate"] != "not_appropriate":
        fixes.append("FIX: issue method_not_permitted needs method_appropriate not_appropriate.")
    if obj["required_method"] == "accrual_required" and obj["receipts_test"] == "at_or_under_limit":
        pass  # allowed (tax shelter)
    if (obj["issue"] == "none") != (obj["finding"] == "compliant"):
        fixes.append("FIX: finding must be compliant exactly when issue is none; otherwise noncompliant.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            expected = None
    if not isinstance(expected, dict):
        errors.append("FAIL: case has no usable expected answer.")
        return errors
    obj, err = _parse(output)
    if err or obj is None:
        errors.append("FAIL: output could not be parsed.")
        return errors
    for k, ev in expected.items():
        if k not in obj:
            errors.append(f"FAIL: missing field {k}.")
            continue
        v = obj[k]
        if type(v) is not type(ev):
            errors.append(f"FAIL: field {k} has wrong type.")
            continue
        if v != ev:
            errors.append(f"FAIL: field {k} is {v!r}, expected {ev!r}.")
    for k in obj:
        if k not in expected:
            errors.append(f"FAIL: unexpected field {k}.")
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
