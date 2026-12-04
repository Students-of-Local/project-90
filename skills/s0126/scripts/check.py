#!/usr/bin/env python3
"""Two-layer checker for s0126."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

MATCH_VALUES = {"match", "mismatch"}
INT_FIELDS = ("total_assets", "total_liabilities", "net_operating_income", "loans_documented", "loans_total")
MATCH_FIELDS = ("assets_match", "liabilities_match")


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if not isinstance(obj.get("institution"), str):
        fixes.append("FIX: institution must be a string copied exactly from the input.")
    for k in INT_FIELDS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
        elif not _is_int(obj[k]):
            fixes.append(f"FIX: {k} must be a whole-number integer, not a string or float.")
    for k in MATCH_FIELDS:
        if obj.get(k) not in MATCH_VALUES:
            fixes.append(f"FIX: {k} must be exactly \"match\" or \"mismatch\".")
    extra = set(obj) - {"institution", *INT_FIELDS, *MATCH_FIELDS}
    if extra:
        fixes.append(f"FIX: Remove keys not in the schema: {sorted(extra)}.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in ("institution", *INT_FIELDS, *MATCH_FIELDS):
        if k not in exp:
            continue
        if k in INT_FIELDS:
            if not _is_int(obj[k]) or obj[k] != exp[k]:
                errors.append(f"FAIL: {k} expected {exp[k]!r}, got {obj[k]!r}.")
        elif obj.get(k) != exp[k]:
            errors.append(f"FAIL: {k} expected {exp[k]!r}, got {obj.get(k)!r}.")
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
