#!/usr/bin/env python3
"""Two-layer checker for s0068 (cash discrepancy / exception review).

Layer 1 (runtime): sees only input and output; checks JSON shape, enums and
internal consistency.  Layer 2 (grade): also compares to case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["store", "register", "exception_type", "discrepancy", "cash_status",
        "cash_result", "exceptions_result", "action"]
ENUMS = {
    "exception_type": ["void", "refund", "no_sale", "discount_override"],
    "cash_status": ["over", "short", "balanced"],
    "cash_result": ["within_tolerance", "exceeds_tolerance"],
    "exceptions_result": ["within_limit", "over_limit"],
    "action": ["no_action", "investigate", "escalate"],
}
TOL = 0.001


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v \
        and v not in (float("inf"), float("-inf"))


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty."]
    try:
        obj = json.loads(text)
    except Exception:
        return None, ["FIX: Output must be one raw JSON object only: no ``` fences, no extra words."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object { ... }."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key \"{k}\".")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Remove unknown key \"{k}\".")
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    for k in ("store", "register"):
        if not isinstance(obj[k], str):
            fixes.append(f"FIX: \"{k}\" must be a string.")
        elif obj[k] not in text:
            fixes.append(f"FIX: \"{k}\" must be copied exactly from the report.")
    for k, allowed in ENUMS.items():
        if not isinstance(obj[k], str) or obj[k] not in allowed:
            fixes.append(f"FIX: \"{k}\" must be one of {allowed}.")
    if not _isnum(obj["discrepancy"]):
        fixes.append("FIX: \"discrepancy\" must be a JSON number (counted minus expected).")
    if fixes:
        return fixes
    d = obj["discrepancy"]
    want = "over" if d > TOL else ("short" if d < -TOL else "balanced")
    if obj["cash_status"] != want:
        fixes.append(f"FIX: discrepancy {d} means cash_status \"{want}\".")
    bad = (obj["cash_result"] == "exceeds_tolerance") + (obj["exceptions_result"] == "over_limit")
    want_action = ENUMS["action"][bad]
    if obj["action"] != want_action:
        fixes.append(f"FIX: with {bad} failed check(s) action must be \"{want_action}\".")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case.get("expected")
    if not isinstance(exp, dict):
        return ["FAIL: case has no expected answer."]
    if set(obj.keys()) != set(exp.keys()):
        errors.append("FAIL: keys differ from expected.")
    for k, ev in exp.items():
        if k not in obj:
            errors.append(f"FAIL: missing {k}.")
            continue
        v = obj[k]
        if isinstance(ev, bool):
            if not isinstance(v, bool) or v != ev:
                errors.append(f"FAIL: {k} wrong.")
        elif isinstance(ev, (int, float)):
            if not _isnum(v) or abs(v - ev) > TOL:
                errors.append(f"FAIL: {k} wrong.")
        elif isinstance(ev, str):
            if not isinstance(v, str) or v != ev:
                errors.append(f"FAIL: {k} wrong.")
        elif v != ev:
            errors.append(f"FAIL: {k} wrong.")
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
