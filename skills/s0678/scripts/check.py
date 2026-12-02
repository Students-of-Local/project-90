#!/usr/bin/env python3
"""Deterministic two-layer checker for s0678."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

LEVELS = ("introductory", "intermediate", "advanced")


def _parse(output: str):
    try:
        return json.loads(output)
    except (ValueError, TypeError):
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        fixes.append("FIX: Output is empty.")
        return fixes
    data = _parse(output)
    if not isinstance(data, dict) or set(data.keys()) != {"entries"}:
        fixes.append("FIX: Output must be a JSON object with exactly one key, \"entries\".")
        return fixes
    if not isinstance(data["entries"], list):
        fixes.append("FIX: \"entries\" must be an array.")
        return fixes
    for i, e in enumerate(data["entries"]):
        if not isinstance(e, dict) or set(e.keys()) != {"author", "year", "title", "level"}:
            fixes.append(f"FIX: Entry {i} must have exactly keys author, year, title, level.")
            continue
        if not isinstance(e["author"], str) or not isinstance(e["title"], str):
            fixes.append(f"FIX: Entry {i} author and title must be strings.")
        if type(e["year"]) is not int:
            fixes.append(f"FIX: Entry {i} year must be an integer.")
        if e["level"] not in LEVELS:
            fixes.append(f"FIX: Entry {i} level must be introductory, intermediate, or advanced.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    data = _parse(output)
    if data != expected:
        errors.append("FAIL: Output does not match the expected bibliography.")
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
