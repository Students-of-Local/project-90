#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ALLOWED_TYPES = {"journal_article", "book", "book_chapter", "report"}


def _parse(output: str):
    try:
        return json.loads(output.strip())
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty. Return the JSON object."]
    if "```" in output:
        fixes.append("FIX: Remove markdown code fences.")
    obj = _parse(output)
    if not isinstance(obj, dict):
        return fixes + ["FIX: Output must be one JSON object."]
    if set(obj.keys()) != {"course_topic", "entries"}:
        fixes.append("FIX: Top-level keys must be exactly course_topic and entries.")
    if not isinstance(obj.get("entries"), list):
        fixes.append("FIX: entries must be an array.")
        return fixes
    for i, e in enumerate(obj["entries"]):
        if not isinstance(e, dict) or set(e.keys()) != {"title", "author", "year", "material_type"}:
            fixes.append(f"FIX: entries[{i}] must have exactly title, author, year, material_type.")
            continue
        y = e["year"]
        if not (isinstance(y, int) and not isinstance(y, bool)):
            fixes.append(f"FIX: entries[{i}].year must be an integer, not a string.")
        if e["material_type"] not in ALLOWED_TYPES:
            fixes.append(f"FIX: entries[{i}].material_type must be one of {sorted(ALLOWED_TYPES)}.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = _parse(output)
    if type(got) is not type(exp):
        return ["FAIL: top-level type mismatch."]
    if got.get("course_topic") != exp.get("course_topic") or type(got.get("course_topic")) is not str:
        errors.append("FAIL: course_topic differs.")
    ge, ee = got.get("entries", []), exp.get("entries", [])
    if len(ge) != len(ee):
        errors.append("FAIL: entry count differs.")
        return errors
    for i, (g, x) in enumerate(zip(ge, ee)):
        for k in ("title", "author", "material_type"):
            if g.get(k) != x.get(k) or type(g.get(k)) is not str:
                errors.append(f"FAIL: entries[{i}].{k} differs.")
        if type(g.get("year")) is not int or g.get("year") != x.get("year"):
            errors.append(f"FAIL: entries[{i}].year differs.")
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
