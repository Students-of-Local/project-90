#!/usr/bin/env python3
"""Two-layer checker for s0467."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FIELDS = [
    ("project", str),
    ("standard", str),
    ("drawing_sheets_reviewed", int),
    ("nonconforming_sheets", int),
    ("estimate_total", float),
    ("recomputed_total", float),
    ("arithmetic_accurate", bool),
    ("verdict", str),
]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    expected_keys = {k for k, _ in FIELDS}
    if set(obj.keys()) != expected_keys:
        fixes.append("FIX: Output must have exactly the keys listed in the format.")
    if obj.get("verdict") not in ("accurate", "inaccurate"):
        fixes.append("FIX: verdict must be 'accurate' or 'inaccurate'.")
    return fixes


def _same(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, float):
        return abs(a - b) < 0.005
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errs = check_runtime(case["input"], output)
    if errs:
        return errs
    obj, _ = _parse(output)
    exp = case["expected"]
    for key, typ in FIELDS:
        if key not in obj:
            errs.append(f"FAIL: missing {key}")
            continue
        if not isinstance(obj[key], typ) or (typ is int and isinstance(obj[key], bool)):
            errs.append(f"FAIL: {key} has wrong type")
            continue
        if not _same(obj[key], exp[key]):
            errs.append(f"FAIL: {key} mismatch")
    return errs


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
