#!/usr/bin/env python3
"""Deterministic two-layer checker for s0626."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FIELDS = ("author", "title", "year", "publisher", "assigned")


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be one JSON object with keys course and entries."]
    if not isinstance(data.get("course"), str):
        fixes.append("FIX: course must be a string.")
    entries = data.get("entries")
    if not isinstance(entries, list):
        fixes.append("FIX: entries must be an array.")
        return fixes
    for i, e in enumerate(entries):
        if not isinstance(e, dict):
            fixes.append(f"FIX: entries[{i}] must be an object.")
            continue
        if not isinstance(e.get("year"), int) or isinstance(e.get("year"), bool):
            fixes.append(f"FIX: entries[{i}].year must be an integer.")
        if e.get("assigned") not in ("yes", "no"):
            fixes.append(f"FIX: entries[{i}].assigned must be yes or no.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = _parse(output)
    exp = case["expected"]
    if data.get("course") != exp["course"]:
        errors.append("FAIL: course differs from expected.")
    got, want = data.get("entries", []), exp["entries"]
    if len(got) != len(want):
        errors.append("FAIL: entry count differs from expected.")
        return errors
    for i, (g, w) in enumerate(zip(got, want)):
        for f in FIELDS:
            gv, wv = g.get(f), w.get(f)
            if type(gv) is not type(wv) or gv != wv:
                errors.append(f"FAIL: entries[{i}].{f} differs from expected.")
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
