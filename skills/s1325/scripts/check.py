#!/usr/bin/env python3
"""Two-layer checker for s1325 (database verification)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DECISIONS = ["verified", "serial_mismatch", "model_mismatch", "location_mismatch",
             "multiple_mismatch", "not_found_in_field"]
KEYS = ["site", "results", "verified_count", "exception_count"]


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    try:
        data = json.loads(output)
    except Exception:
        return ["FIX: Output must be one JSON object only, no ``` fences, no extra text."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    for k in KEYS:
        if k not in data:
            fixes.append(f"FIX: Missing key {k}.")
    for k in data:
        if k not in KEYS:
            fixes.append(f"FIX: Remove unknown key {k}.")
    if fixes:
        return fixes
    if not isinstance(data["site"], str) or data["site"] not in text:
        fixes.append("FIX: site must be the site name copied exactly from the input.")
    res = data["results"]
    if not isinstance(res, list) or not res:
        return fixes + ["FIX: results must be a non-empty list."]
    verified = 0
    for i, r in enumerate(res):
        if not isinstance(r, dict) or set(r.keys()) != {"asset_tag", "decision"}:
            fixes.append(f"FIX: results[{i}] must have exactly asset_tag and decision.")
            continue
        if not isinstance(r["asset_tag"], str) or r["asset_tag"] not in text:
            fixes.append(f"FIX: results[{i}].asset_tag must be copied from the input.")
        if r["decision"] not in DECISIONS:
            fixes.append(f"FIX: results[{i}].decision must be one of {DECISIONS}.")
        elif r["decision"] == "verified":
            verified += 1
    for k in ("verified_count", "exception_count"):
        if not _is_int(data[k]):
            fixes.append(f"FIX: {k} must be an integer.")
    if not fixes:
        if data["verified_count"] != verified:
            fixes.append("FIX: verified_count must equal the number of verified results.")
        if data["exception_count"] != len(res) - verified:
            fixes.append("FIX: exception_count must equal results minus verified.")
    return fixes


def _eq(a: Any, b: Any, path: str, errs: list[str]) -> None:
    if isinstance(b, bool):
        if a is not b:
            errs.append(f"FAIL: {path} wrong.")
    elif isinstance(b, str):
        if not isinstance(a, str) or a != b:
            errs.append(f"FAIL: {path} wrong.")
    elif isinstance(b, (int, float)):
        if isinstance(a, bool) or not isinstance(a, (int, float)):
            errs.append(f"FAIL: {path} wrong type.")
        elif isinstance(b, int) and not _is_int(a):
            errs.append(f"FAIL: {path} must be whole.")
        elif abs(a - b) > 1e-9:
            errs.append(f"FAIL: {path} wrong.")
    elif isinstance(b, dict):
        if not isinstance(a, dict) or set(a.keys()) != set(b.keys()):
            errs.append(f"FAIL: {path} keys wrong.")
            return
        for k in b:
            _eq(a[k], b[k], f"{path}.{k}", errs)
    elif isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b):
            errs.append(f"FAIL: {path} list wrong.")
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _eq(x, y, f"{path}[{i}]", errs)
    elif a != b:
        errs.append(f"FAIL: {path} wrong.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    _eq(json.loads(output), case["expected"], "answer", errors)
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
