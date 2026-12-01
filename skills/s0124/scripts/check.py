#!/usr/bin/env python3
"""Two-layer checker for s0124 (accounting method compliance finding)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["taxpayer", "determination", "finding", "action", "excess_thousands"]
TABLE = {
    "books_return_mismatch": ("noncompliant", "reconcile_records"),
    "unapproved_change": ("noncompliant", "require_form_3115"),
    "accrual_permitted": ("compliant", "accept_method"),
    "over_threshold": ("noncompliant", "require_accrual"),
    "within_threshold": ("compliant", "accept_method"),
}
DETS = ["compliant", "noncompliant"]
ACTIONS = ["reconcile_records", "require_form_3115", "accept_method", "require_accrual"]


def _parse(output: Any):
    if not isinstance(output, str):
        return None, "FIX: Output must be a JSON text."
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty."
    if text.startswith("```"):
        lines = text.split("\n")
        if len(lines) >= 3 and lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()
    try:
        obj = json.loads(text)
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with only the one JSON object, nothing before or after it."
    if not isinstance(obj, dict):
        return None, "FIX: Output must be a JSON object."
    return obj, None


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _shape(obj: dict) -> list[str]:
    fixes: list[str] = []
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Remove unknown key '{k}'.")
    if fixes:
        return fixes
    if not isinstance(obj["taxpayer"], str):
        fixes.append("FIX: 'taxpayer' must be a string.")
    if not isinstance(obj["determination"], str) or obj["determination"] not in DETS:
        fixes.append("FIX: 'determination' must be compliant or noncompliant.")
    if not isinstance(obj["finding"], str) or obj["finding"] not in TABLE:
        fixes.append("FIX: 'finding' must be one of: " + ", ".join(TABLE) + ".")
    if not isinstance(obj["action"], str) or obj["action"] not in ACTIONS:
        fixes.append("FIX: 'action' must be one of: " + ", ".join(ACTIONS) + ".")
    if not _is_int(obj["excess_thousands"]):
        fixes.append("FIX: 'excess_thousands' must be a whole number without quotes or decimals.")
    elif obj["excess_thousands"] < 0:
        fixes.append("FIX: 'excess_thousands' cannot be negative.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = _shape(obj)
    if fixes:
        return fixes
    src = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if obj["taxpayer"] not in src:
        fixes.append("FIX: 'taxpayer' must be the taxpayer name copied exactly from the input.")
    det, act = TABLE[obj["finding"]]
    if obj["determination"] != det:
        fixes.append(f"FIX: finding {obj['finding']} requires determination {det}.")
    if obj["action"] != act:
        fixes.append(f"FIX: finding {obj['finding']} requires action {act}.")
    if obj["finding"] == "over_threshold":
        if obj["excess_thousands"] <= 0:
            fixes.append("FIX: over_threshold needs excess_thousands = receipts minus threshold (positive).")
    elif obj["excess_thousands"] != 0:
        fixes.append("FIX: excess_thousands must be 0 unless finding is over_threshold.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input", ""), output)
    obj, err = _parse(output)
    if err or obj is None:
        return errors or ["FAIL: unparseable output."]
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            return errors + ["FAIL: expected answer is not JSON."]
    if not isinstance(expected, dict):
        return errors + ["FAIL: no expected answer."]
    if set(obj.keys()) != set(expected.keys()):
        errors.append("FAIL: keys differ from expected.")
    for k, ev in expected.items():
        if k not in obj:
            continue
        v = obj[k]
        if _is_int(ev):
            if not _is_int(v) or v != ev:
                errors.append(f"FAIL: '{k}' expected {ev!r}.")
        elif isinstance(ev, str):
            if not isinstance(v, str) or v != ev:
                errors.append(f"FAIL: '{k}' expected {ev!r}.")
        else:
            if v != ev or type(v) is not type(ev):
                errors.append(f"FAIL: '{k}' differs from expected.")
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
