#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["dataset_id", "data_type", "sample_count", "quality_status", "mean_signal", "detected_fraction"]
TYPES = {"data_type": str, "dataset_id": str, "quality_status": str, "sample_count": int}
ENUM_DATA = {"microarray", "genomic_sequence", "proteomics"}
ENUM_STATUS = {"pass", "warn", "fail"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if obj is None:
        return errs
    fixes = []
    for k in REQUIRED:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    for k in set(obj) - set(REQUIRED):
        fixes.append(f"FIX: Remove extra key {k}.")
    if obj.get("data_type") not in ENUM_DATA:
        fixes.append("FIX: data_type must be microarray, genomic_sequence, or proteomics.")
    if obj.get("quality_status") not in ENUM_STATUS:
        fixes.append("FIX: quality_status must be pass, warn, or fail.")
    return fixes


def _num_ok(a: Any, b: float) -> bool:
    if isinstance(a, bool) or not isinstance(a, (int, float)):
        return False
    tol = max(1e-9, abs(b) * 1e-6)
    return abs(a - b) <= tol


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errs = check_runtime(case["input"], output)
    if errs:
        return errs
    obj = json.loads(output)
    exp = case["expected"]
    for k in TYPES:
        if type(obj[k]) is not TYPES[k]:
            errs.append(f"FAIL: {k} has wrong type.")
        elif obj[k] != exp[k]:
            errs.append(f"FAIL: {k} mismatch.")
    if type(obj["sample_count"]) is not int:
        errs.append("FAIL: sample_count must be an integer.")
    for k in ("mean_signal", "detected_fraction"):
        if not _num_ok(obj[k], exp[k]):
            errs.append(f"FAIL: {k} mismatch.")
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
