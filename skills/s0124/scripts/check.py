#!/usr/bin/env python3
"""Two-layer checker for s0124.

Layer 1 (check_runtime): sees only the input and the candidate output. Verifies format.
Layer 2 (check_grade): adds comparison against case["expected"], field by field, with type checks.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["appropriate", "compliant", "methods_reviewed", "provisions_cited", "rationale"]


def _parse(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty. Return one JSON object."]
    if text.startswith("```"):
        return None, ["FIX: Remove the markdown code fence. Return raw JSON only."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg}). Return one JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Top-level value must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if list(obj.keys()) != KEYS:
        fixes.append(f"FIX: Keys must be exactly {KEYS} in that order. Found {list(obj.keys())}.")
        return fixes
    if type(obj["appropriate"]) is not bool:
        fixes.append("FIX: 'appropriate' must be the JSON boolean true or false, not a string.")
    if type(obj["compliant"]) is not bool:
        fixes.append("FIX: 'compliant' must be the JSON boolean true or false, not a string.")
    for key in ("methods_reviewed", "provisions_cited"):
        val = obj[key]
        if type(val) is not list or not all(type(x) is str for x in val):
            fixes.append(f"FIX: '{key}' must be an array of strings.")
    if type(obj["rationale"]) is not str or not obj["rationale"].strip():
        fixes.append("FIX: 'rationale' must be a non-empty string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for key in ("appropriate", "compliant"):
        if type(obj[key]) is not type(exp[key]) or obj[key] != exp[key]:
            errors.append(f"FAIL: '{key}' expected {exp[key]!r}, got {obj[key]!r}.")
    for key in ("methods_reviewed", "provisions_cited"):
        if obj[key] != exp[key]:
            errors.append(f"FAIL: '{key}' expected {exp[key]!r}, got {obj[key]!r}.")
    if type(obj["rationale"]) is not str or obj["rationale"].strip() != str(exp["rationale"]).strip():
        errors.append("FAIL: 'rationale' does not match expected text.")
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
