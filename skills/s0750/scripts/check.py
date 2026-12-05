#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        fixes.append("FIX: Output is empty.")
        return fixes
    try:
        data = json.loads(output)
    except json.JSONDecodeError:
        fixes.append("FIX: Output must be a JSON object.")
        return fixes
    if not isinstance(data, dict):
        fixes.append("FIX: Output must be a JSON object.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    expected = case["expected"]
    if type(data.get("misspelled_count")) is not int:
        errors.append("FAIL: misspelled_count must be an integer.")
    elif data["misspelled_count"] != expected["misspelled_count"]:
        errors.append("FAIL: misspelled_count mismatch.")
    got = data.get("corrections")
    exp = expected["corrections"]
    if not isinstance(got, list) or len(got) != len(exp):
        errors.append("FAIL: corrections length mismatch.")
        return errors
    for g, e in zip(got, exp):
        if not isinstance(g, dict):
            errors.append("FAIL: correction item must be an object.")
            continue
        for key in ("as_written", "correct_spelling", "status"):
            if type(g.get(key)) is not str or g.get(key) != e[key]:
                errors.append(f"FAIL: {key} mismatch.")
        if set(g.keys()) != {"as_written", "correct_spelling", "status"}:
            errors.append("FAIL: unexpected keys in correction item.")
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
