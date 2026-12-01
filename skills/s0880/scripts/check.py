#!/usr/bin/env python3
"""Checker for s0880: prisoner identification and charges record."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SEVERITIES = {"felony", "misdemeanor", "infraction"}


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    try:
        return json.loads(text), None
    except json.JSONDecodeError as exc:
        return None, f"FIX: Output is not valid JSON ({exc.msg}). Output only the JSON object."


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for key in ("booking_id", "prisoner_name", "date_of_birth", "charges"):
        if key not in obj:
            fixes.append(f"FIX: Missing key '{key}'.")
    charges = obj.get("charges")
    if isinstance(charges, list):
        for i, c in enumerate(charges):
            if not isinstance(c, dict):
                fixes.append(f"FIX: charges[{i}] must be an object.")
                continue
            if c.get("severity") not in SEVERITIES:
                fixes.append(f"FIX: charges[{i}].severity must be felony, misdemeanor, or infraction.")
    elif "charges" in obj:
        fixes.append("FIX: charges must be an array.")
    return fixes


def _same(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return set(a) == set(b) and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    expected = case["expected"]
    if not _same(obj, expected):
        errors.append("FAIL: Record does not match the expected identification and charges.")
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
