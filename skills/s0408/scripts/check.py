#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except (ValueError, TypeError):
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data = _parse(output)
    if not isinstance(data, dict) or set(data.keys()) != {"assignments"}:
        return ["FIX: Output must be a JSON object with only the key 'assignments'."]
    if not isinstance(data["assignments"], list):
        return ["FIX: 'assignments' must be an array."]
    for i, a in enumerate(data["assignments"]):
        if not isinstance(a, dict) or set(a.keys()) != {"job", "worker", "machine", "hours", "start_week"}:
            fixes.append(f"FIX: Assignment {i} must have exactly job, worker, machine, hours, start_week.")
            continue
        if type(a["hours"]) not in (int, float):
            fixes.append(f"FIX: Assignment {i} hours must be a number.")
        if type(a["start_week"]) is not int:
            fixes.append(f"FIX: Assignment {i} start_week must be an integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got = _parse(output)
    exp = case["expected"]
    if got != exp:
        errors.append("FAIL: Output differs from expected assignment plan.")
    if len(got["assignments"]) != len(exp["assignments"]):
        errors.append("FAIL: Wrong number of assignments.")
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
