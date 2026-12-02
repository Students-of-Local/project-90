#!/usr/bin/env python3
"""Two-layer checker for s0880."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ["full_name", "booking_number", "date_of_birth", "sex", "charges"]
SEX = {"male", "female", "unknown"}
DEG = {"felony", "misdemeanor", "infraction"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception:
        return None, ["FIX: Output must be a single valid JSON object with no fences."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    fixes = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys full_name, booking_number, date_of_birth, sex, charges.")
    if not isinstance(obj.get("date_of_birth"), str) or not DATE_RE.match(obj.get("date_of_birth", "")):
        fixes.append("FIX: date_of_birth must be YYYY-MM-DD.")
    if obj.get("sex") not in SEX:
        fixes.append("FIX: sex must be male, female, or unknown.")
    if not isinstance(obj.get("charges"), list):
        fixes.append("FIX: charges must be an array.")
    else:
        for c in obj["charges"]:
            if not isinstance(c, dict) or set(c.keys()) != {"statute", "description", "degree"}:
                fixes.append("FIX: each charge needs statute, description, degree only.")
                break
            if c.get("degree") not in DEG:
                fixes.append("FIX: degree must be felony, misdemeanor, or infraction.")
                break
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output)
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: type mismatch for {k}.")
        elif obj[k] != exp[k]:
            errors.append(f"FAIL: {k} differs from expected.")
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
