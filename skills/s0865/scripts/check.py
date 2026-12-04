#!/usr/bin/env python3
"""Two-layer checker for s0865.

check_runtime sees only the input and the candidate output and names the
rule that failed. check_grade adds the hidden comparison against expected.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FIELDS = [
    "facility",
    "report_date",
    "animals_recorded",
    "animals_fed",
    "supply_item",
    "units_on_hand",
    "units_reordered",
    "reconciled",
]
INT_FIELDS = {"animals_recorded", "animals_fed", "units_on_hand", "units_reordered"}
STR_FIELDS = {"facility", "report_date", "supply_item", "reconciled"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except (ValueError, TypeError):
        return None, ["FIX: The reply must be a single JSON object with no surrounding text."]
    if not isinstance(obj, dict):
        return None, ["FIX: The reply must be a JSON object."]
    return obj, []


def _type_fixes(obj: dict) -> list[str]:
    fixes: list[str] = []
    for key in FIELDS:
        if key not in obj:
            fixes.append(f"FIX: Field {key} is missing.")
            continue
        val = obj[key]
        if key in INT_FIELDS:
            if isinstance(val, bool) or not isinstance(val, int):
                fixes.append(f"FIX: Field {key} must be an integer, not a string or float.")
        elif key in STR_FIELDS:
            if not isinstance(val, str):
                fixes.append(f"FIX: Field {key} must be a string.")
    extra = set(obj) - set(FIELDS)
    if extra:
        fixes.append("FIX: Remove fields that are not in the output format.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if obj is None:
        return errs
    fixes = _type_fixes(obj)
    if fixes:
        return fixes
    if not DATE_RE.match(obj["report_date"]):
        fixes.append("FIX: report_date must use the YYYY-MM-DD form.")
    if obj["reconciled"] not in ("matches", "short", "over"):
        fixes.append("FIX: reconciled must be one of matches, short, over.")
    if obj["units_reordered"] < 0:
        fixes.append("FIX: units_reordered cannot be negative.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for key in FIELDS:
        if key in INT_FIELDS:
            if obj[key] != exp[key] or type(obj[key]) is not int:
                errors.append(f"FAIL: {key} does not match the expected value.")
        else:
            if obj[key] != exp[key]:
                errors.append(f"FAIL: {key} does not match the expected value.")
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
