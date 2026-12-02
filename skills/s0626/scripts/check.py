#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        fixes.append("FIX: Output is empty.")
        return fixes
    obj = _parse(output)
    if not isinstance(obj, dict):
        fixes.append("FIX: Output must be one JSON object.")
        return fixes
    if set(obj.keys()) != {"course_topic", "entries"}:
        fixes.append("FIX: Output must have exactly keys course_topic and entries.")
    if not isinstance(obj.get("entries"), list):
        fixes.append("FIX: entries must be an array.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = _parse(output)
    if type(obj["course_topic"]) is not str or obj["course_topic"] != exp["course_topic"]:
        errors.append("FAIL: course_topic differs.")
    if type(obj["entries"]) is not list or len(obj["entries"]) != len(exp["entries"]):
        errors.append("FAIL: entries count differs.")
        return errors
    for got, want in zip(obj["entries"], exp["entries"]):
        if type(got) is not dict or set(got.keys()) != {"author", "title", "year"}:
            errors.append("FAIL: entry keys differ.")
            continue
        for k in ("author", "title"):
            if type(got[k]) is not str or got[k] != want[k]:
                errors.append(f"FAIL: {k} differs.")
        if type(got["year"]) is not int or got["year"] != want["year"]:
            errors.append("FAIL: year differs.")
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
