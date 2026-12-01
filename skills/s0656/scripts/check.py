#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as e:
        return None, f"FIX: Output is not valid JSON ({e}). Return only the JSON object."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict) or set(obj.keys()) != {"course_topic", "entries"}:
        fixes.append("FIX: Top level must be an object with exactly course_topic and entries.")
        return fixes
    if not isinstance(obj["entries"], list):
        fixes.append("FIX: entries must be an array.")
    for i, e in enumerate(obj["entries"] if isinstance(obj["entries"], list) else []):
        if not isinstance(e, dict) or set(e.keys()) != {"title", "author", "year", "source", "type"}:
            fixes.append(f"FIX: entry {i} must have exactly title, author, year, source, type.")
            continue
        if type(e["year"]) is not int:
            fixes.append(f"FIX: entry {i} year must be an integer.")
        if e["type"] not in ("book", "article", "chapter"):
            fixes.append(f"FIX: entry {i} type must be book, article, or chapter.")
    return fixes


def _canon(v):
    return json.dumps(v, sort_keys=True, ensure_ascii=False)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    if type(obj) is not dict or set(obj) != set(exp):
        return ["FAIL: top-level keys differ from expected."]
    if obj["course_topic"] != exp["course_topic"]:
        errors.append("FAIL: course_topic differs.")
    if type(obj["entries"]) is not list or len(obj["entries"]) != len(exp["entries"]):
        errors.append("FAIL: entries count differs.")
        return errors
    for i, (g, e) in enumerate(zip(obj["entries"], exp["entries"])):
        if type(g) is not dict or set(g) != set(e):
            errors.append(f"FAIL: entry {i} keys differ.")
            continue
        for k in e:
            if type(g[k]) is not type(e[k]) or _canon(g[k]) != _canon(e[k]):
                errors.append(f"FAIL: entry {i} field {k} differs.")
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
