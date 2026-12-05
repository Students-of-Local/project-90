#!/usr/bin/env python3
"""Deterministic two-layer checker for s0593."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VALID_RECS = {"ACCEPT", "REJECT"}
VALID_DEC = {"eligibility", "documented_amount", "evidence_status"}
KEYS = {"recommendation", "claim_id", "controlling_rule", "deciding_fact", "settlement_offer"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except json.JSONDecodeError as exc:
        return None, f"FIX: Output is not valid JSON ({exc.msg})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != KEYS:
        fixes.append("FIX: Output must have exactly the keys recommendation, claim_id, controlling_rule, deciding_fact, settlement_offer.")
    if obj.get("recommendation") not in VALID_RECS:
        fixes.append("FIX: recommendation must be ACCEPT or REJECT.")
    if obj.get("deciding_fact") not in VALID_DEC:
        fixes.append("FIX: deciding_fact must be eligibility, documented_amount, or evidence_status.")
    so = obj.get("settlement_offer")
    if type(so) not in (int, float) or isinstance(so, bool):
        fixes.append("FIX: settlement_offer must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for key in KEYS:
        if key not in exp:
            continue
        if key == "settlement_offer":
            if type(obj[key]) not in (int, float) or abs(float(obj[key]) - float(exp[key])) >= 0.5:
                errors.append(f"FAIL: settlement_offer expected {exp[key]} got {obj[key]}.")
        else:
            if type(obj[key]) is not type(exp[key]) or obj[key] != exp[key]:
                errors.append(f"FAIL: {key} expected {exp[key]!r} got {obj[key]!r}.")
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
