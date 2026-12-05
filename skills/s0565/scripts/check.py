#!/usr/bin/env python3
"""Two-layer checker for s0565."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ["sample_id", "collection_date", "analyte", "value", "unit", "status"]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Keys must be exactly sample_id, collection_date, analyte, value, unit, status in that order.")
    if not isinstance(obj.get("value"), (int, float)) or isinstance(obj.get("value"), bool):
        fixes.append("FIX: value must be a JSON number, not a string.")
    if not DATE_RE.match(str(obj.get("collection_date", ""))):
        fixes.append("FIX: collection_date must be YYYY-MM-DD.")
    if obj.get("status") not in ("entered", "flagged"):
        fixes.append("FIX: status must be entered or flagged.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output.strip())
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} has wrong type.")
        elif isinstance(ev, float):
            if abs(ev - ov) > 1e-9:
                errors.append(f"FAIL: {k} differs.")
        elif ev != ov:
            errors.append(f"FAIL: {k} differs.")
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
