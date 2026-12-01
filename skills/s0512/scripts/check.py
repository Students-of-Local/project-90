#!/usr/bin/env python3
"""Two-layer checker for s0512."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DATA_TYPES = {"vector", "raster", "tabular"}
SOURCE_TYPES = {"government", "academic", "commercial"}
ACCESS_METHODS = {"download", "web_service", "request"}
KEYS = ["dataset", "data_type", "source_type", "access_method"]


def _parse(output: str) -> dict | None:
    try:
        obj = json.loads(output.strip())
    except (json.JSONDecodeError, ValueError):
        return None
    return obj if isinstance(obj, dict) else None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty. Return the JSON object."]
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output must be a single JSON object with no fences or extra text."]
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Use exactly the keys dataset, data_type, source_type, access_method.")
    if not isinstance(obj.get("dataset"), str) or not obj.get("dataset"):
        fixes.append("FIX: dataset must be a non-empty string copied from the need.")
    if not (isinstance(obj.get("data_type"), str) and obj.get("data_type") in DATA_TYPES):
        fixes.append("FIX: data_type must be vector, raster, or tabular.")
    if not (isinstance(obj.get("source_type"), str) and obj.get("source_type") in SOURCE_TYPES):
        fixes.append("FIX: source_type must be government, academic, or commercial.")
    if not (isinstance(obj.get("access_method"), str) and obj.get("access_method") in ACCESS_METHODS):
        fixes.append("FIX: access_method must be download, web_service, or request.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: {k} has wrong JSON type.")
        elif obj[k] != exp[k]:
            errors.append(f"FAIL: {k} does not match expected.")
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
