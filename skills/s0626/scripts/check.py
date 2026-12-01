#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FORMATS = {"book", "article", "report"}
KEYS = ["author", "year", "title", "publisher", "format"]


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as e:
        return None, f"FIX: Output is not valid JSON ({e.__class__.__name__}). Return one JSON object only."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict) or set(obj) != {"course_topic", "entries"}:
        fixes.append("FIX: Top level must have exactly course_topic and entries.")
        return fixes
    if not isinstance(obj["entries"], list):
        fixes.append("FIX: entries must be an array.")
        return fixes
    for i, e in enumerate(obj["entries"]):
        if not isinstance(e, dict) or set(e) != set(KEYS):
            fixes.append(f"FIX: entry {i} must have exactly the keys {KEYS}.")
            continue
        if type(e["year"]) is not int:
            fixes.append(f"FIX: entry {i} year must be an integer, not a string or float.")
        if e["format"] not in FORMATS:
            fixes.append(f"FIX: entry {i} format must be book, article or report.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if type(obj["course_topic"]) is not str or obj["course_topic"] != exp["course_topic"]:
        errors.append("FAIL: course_topic differs from expected.")
    if len(obj["entries"]) != len(exp["entries"]):
        errors.append("FAIL: entry count differs from expected.")
        return errors
    for i, (g, e) in enumerate(zip(obj["entries"], exp["entries"])):
        for k in KEYS:
            if type(g[k]) is not type(e[k]) or g[k] != e[k]:
                errors.append(f"FAIL: entry {i} field {k} differs from expected.")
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
