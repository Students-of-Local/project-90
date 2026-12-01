#!/usr/bin/env python3
"""Two-layer checker for s0865."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VALID_TYPES = {"report", "inventory", "maintenance"}
KEYS = ["record_type", "date", "animal_count", "entries"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output.strip())
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Use exactly the keys record_type, date, animal_count, entries.")
    if obj.get("record_type") not in VALID_TYPES:
        fixes.append("FIX: record_type must be report, inventory, or maintenance.")
    if type(obj.get("animal_count")) is not int:
        fixes.append("FIX: animal_count must be an integer, not a string.")
    if not isinstance(obj.get("entries"), list) or not all(isinstance(e, str) for e in obj.get("entries", [])):
        fixes.append("FIX: entries must be a list of strings.")
    return fixes


def _same(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return set(a) == set(b) and all(_same(a[k], b[k]) for k in a)
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        if not _same(obj.get(k), exp.get(k)):
            errors.append(f"FAIL: {k} differs from expected.")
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
