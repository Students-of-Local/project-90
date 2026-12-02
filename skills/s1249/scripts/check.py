#!/usr/bin/env python3
"""Two-layer checker for s1249 license application verification."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["applicant_name", "documents_complete", "fee_status", "age_requirement_met", "prior_revocation_clear", "qualified"]
DOC_VALUES = {"complete", "incomplete"}
FEE_VALUES = {"paid_in_full", "underpaid", "overpaid"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single JSON object with no extra text."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must contain exactly the keys applicant_name, documents_complete, fee_status, age_requirement_met, prior_revocation_clear, qualified.")
    if obj.get("documents_complete") not in DOC_VALUES:
        fixes.append("FIX: documents_complete must be \"complete\" or \"incomplete\".")
    if obj.get("fee_status") not in FEE_VALUES:
        fixes.append("FIX: fee_status must be paid_in_full, underpaid or overpaid.")
    for k in ("age_requirement_met", "prior_revocation_clear", "qualified"):
        if not isinstance(obj.get(k), bool):
            fixes.append(f"FIX: {k} must be a JSON boolean true or false.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    expected = case["expected"]
    for k in KEYS:
        ev = expected[k]
        gv = obj[k]
        if type(ev) is not type(gv):
            errors.append(f"FAIL: {k} has wrong JSON type.")
        elif gv != ev:
            errors.append(f"FAIL: {k} expected {ev!r} got {gv!r}.")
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
