#!/usr/bin/env python3
"""Deterministic checker for s0900 (surveillance observation log)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FIELDS = ["time", "location", "subject", "activity"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc}). Return one JSON object only."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: Top-level value must be a JSON object."]
    if set(data.keys()) != {"log_title", "entries"}:
        fixes.append("FIX: Top-level keys must be exactly log_title and entries.")
    if not isinstance(data.get("log_title"), str):
        fixes.append("FIX: log_title must be a string.")
    entries = data.get("entries")
    if not isinstance(entries, list):
        fixes.append("FIX: entries must be an array.")
        return fixes
    for i, e in enumerate(entries):
        if not isinstance(e, dict) or set(e.keys()) != set(FIELDS):
            fixes.append(f"FIX: entries[{i}] must have exactly keys time, location, subject, activity.")
            continue
        for f in FIELDS:
            if not isinstance(e[f], str):
                fixes.append(f"FIX: entries[{i}].{f} must be a string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    exp = case["expected"]
    if type(data["log_title"]) is not type(exp["log_title"]) or data["log_title"] != exp["log_title"]:
        errors.append("FAIL: log_title does not match expected.")
    if not isinstance(data["entries"], list) or len(data["entries"]) != len(exp["entries"]):
        errors.append("FAIL: entries count does not match expected.")
        return errors
    for i, (got, want) in enumerate(zip(data["entries"], exp["entries"])):
        for f in FIELDS:
            if type(got.get(f)) is not type(want[f]) or got.get(f) != want[f]:
                errors.append(f"FAIL: entries[{i}].{f} does not match expected.")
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
