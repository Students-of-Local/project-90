#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"under", "on_plan", "over"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict) or set(data) != {"study", "lines"}:
        fixes.append("FIX: Top level must be an object with exactly the keys study and lines.")
        return fixes
    if not isinstance(data["study"], str):
        fixes.append("FIX: study must be a string.")
    if not isinstance(data["lines"], list):
        fixes.append("FIX: lines must be an array.")
        return fixes
    for i, row in enumerate(data["lines"]):
        if not isinstance(row, dict) or set(row) != {"line", "planned", "disbursed", "remaining", "status"}:
            fixes.append(f"FIX: lines[{i}] must have exactly line, planned, disbursed, remaining, status.")
            continue
        for key in ("planned", "disbursed", "remaining"):
            v = row[key]
            if not (isinstance(v, int) and not isinstance(v, bool)):
                fixes.append(f"FIX: lines[{i}].{key} must be an integer.")
        if row["status"] not in STATUSES:
            fixes.append(f"FIX: lines[{i}].status must be under, on_plan or over.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    got = json.loads(output)
    if got.get("study") != expected["study"]:
        errors.append("FAIL: study differs.")
    if len(got["lines"]) != len(expected["lines"]):
        errors.append("FAIL: wrong number of lines.")
        return errors
    for i, (g, e) in enumerate(zip(got["lines"], expected["lines"])):
        for key in ("line", "status"):
            if g.get(key) != e[key]:
                errors.append(f"FAIL: lines[{i}].{key} differs.")
        for key in ("planned", "disbursed", "remaining"):
            if type(g.get(key)) is not int or g[key] != e[key]:
                errors.append(f"FAIL: lines[{i}].{key} differs.")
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
