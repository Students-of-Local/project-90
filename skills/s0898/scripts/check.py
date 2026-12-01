#!/usr/bin/env python3
"""Two-layer checker for s0898."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DESTS = {"supervisor", "crime_lab", "court_official"}
KEYS = ["evidence_id", "destination", "purpose", "submitted_on"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output.strip())
    except (json.JSONDecodeError, ValueError):
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Use exactly the keys evidence_id, destination, purpose, submitted_on.")
    if obj.get("destination") not in DESTS:
        fixes.append("FIX: destination must be supervisor, crime_lab, or court_official.")
    if obj.get("purpose") != "legal_proceeding":
        fixes.append("FIX: purpose must be legal_proceeding.")
    return fixes


def _same_value(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, _ = _parse(output)
    if obj is None or errors:
        return errors or ["FAIL: unparseable output"]
    exp = case["expected"]
    for k in KEYS:
        if k not in obj or not _same_value(obj[k], exp.get(k)):
            errors.append(f"FAIL: field {k} does not match expected.")
    if set(obj.keys()) - set(KEYS):
        errors.append("FAIL: extra keys present.")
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
