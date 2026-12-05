#!/usr/bin/env python3
"""Two-layer checker for s1255."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ACTIONS = {"transcribe", "type", "proofread", "distribute", "file", "schedule"}
RESULTS = {"completed", "pending"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    data = _parse(output)
    if not isinstance(data, dict) or set(data.keys()) != {"items"} or not isinstance(data["items"], list):
        return ["FIX: Output must be a JSON object with exactly one key, items, holding a list."]
    for i, it in enumerate(data["items"]):
        if not isinstance(it, dict):
            fixes.append(f"FIX: items[{i}] must be an object.")
            continue
        if it.get("action") not in ACTIONS:
            fixes.append(f"FIX: items[{i}].action must be one of {sorted(ACTIONS)}.")
        if it.get("result") not in RESULTS:
            fixes.append(f"FIX: items[{i}].result must be completed or pending.")
        if not isinstance(it.get("date"), str) or not DATE_RE.match(it["date"]):
            fixes.append(f"FIX: items[{i}].date must be YYYY-MM-DD.")
        if type(it.get("count")) is not int:
            fixes.append(f"FIX: items[{i}].count must be an integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got = _parse(output)
    exp = case["expected"]
    if got != exp:
        errors.append("FAIL: output does not match expected answer.")
    if type(got) is not dict or got.keys() != exp.keys():
        errors.append("FAIL: top-level structure differs.")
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
