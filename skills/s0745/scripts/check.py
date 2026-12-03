#!/usr/bin/env python3
"""Two-layer checker for s0745 (archive maintenance record)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUS = {"filed", "renamed", "retired"}
KIND = {"image", "photo", "work_product"}


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object with no fences or prose."]
    for k in ("archive_name", "review_date", "entries", "filed_count",
              "renamed_count", "retired_count", "total_kb"):
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    if fixes:
        return fixes
    entries = obj["entries"]
    if not isinstance(entries, list):
        return ["FIX: entries must be a list."]
    for i, e in enumerate(entries):
        if not isinstance(e, dict):
            fixes.append(f"FIX: entry {i} must be an object.")
            continue
        if e.get("kind") not in KIND:
            fixes.append(f"FIX: entry {i} kind must be image, photo, or work_product.")
        if e.get("status") not in STATUS:
            fixes.append(f"FIX: entry {i} status must be filed, renamed, or retired.")
        sz = e.get("size_kb")
        if not (isinstance(sz, int) and not isinstance(sz, bool)):
            fixes.append(f"FIX: entry {i} size_kb must be an integer with no commas.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = _parse(output)
    for k in ("archive_name", "review_date"):
        if not (type(obj[k]) is str and obj[k] == exp[k]):
            errors.append(f"FAIL: {k} mismatch.")
    for k in ("filed_count", "renamed_count", "retired_count", "total_kb"):
        v = obj[k]
        if not (type(v) is int and v == exp[k]):
            errors.append(f"FAIL: {k} mismatch.")
    if obj["entries"] != exp["entries"]:
        errors.append("FAIL: entries mismatch.")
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
