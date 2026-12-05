#!/usr/bin/env python3
"""Two-layer checker for s0880 (prisoner identification and charges record)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SEX = {"male", "female", "unspecified"}
DEGREE = {"felony", "misdemeanor", "infraction"}
KEYS = ["full_name", "date_of_birth", "sex", "booking_number", "charges"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({e})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict) or list(obj.keys()) != KEYS:
        fixes.append("FIX: Output must be an object with keys in order: " + ", ".join(KEYS) + ".")
        return fixes
    if not isinstance(obj["full_name"], str):
        fixes.append("FIX: full_name must be a string.")
    if not isinstance(obj["date_of_birth"], str) or not DATE_RE.match(obj["date_of_birth"]):
        fixes.append("FIX: date_of_birth must be YYYY-MM-DD.")
    if obj["sex"] not in SEX:
        fixes.append("FIX: sex must be male, female, or unspecified.")
    if not isinstance(obj["booking_number"], str):
        fixes.append("FIX: booking_number must be a string.")
    if not isinstance(obj["charges"], list):
        fixes.append("FIX: charges must be an array.")
    else:
        for i, c in enumerate(obj["charges"]):
            if not isinstance(c, dict) or list(c.keys()) != ["statute", "description", "degree"]:
                fixes.append(f"FIX: charge {i} must have keys statute, description, degree.")
                continue
            if c["degree"] not in DEGREE:
                fixes.append(f"FIX: charge {i} degree must be felony, misdemeanor, or infraction.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output)
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: {k} has wrong type.")
        elif obj[k] != exp[k]:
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
