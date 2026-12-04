#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> tuple[Any, list[str]]:
    text = output.strip()
    try:
        return json.loads(text), []
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg}). Return only the JSON object."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    fixes: list[str] = []
    for key in ("part_number", "overall", "results"):
        if key not in obj:
            fixes.append(f"FIX: Missing required key '{key}'.")
    if obj.get("overall") not in ("pass", "fail"):
        fixes.append("FIX: 'overall' must be 'pass' or 'fail'.")
    results = obj.get("results")
    if not isinstance(results, list):
        fixes.append("FIX: 'results' must be an array.")
    else:
        for i, r in enumerate(results):
            if not isinstance(r, dict) or r.get("status") not in ("match", "mismatch", "missing"):
                fixes.append(f"FIX: results[{i}].status must be match, mismatch, or missing.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if type(obj["part_number"]) is not str or obj["part_number"] != exp["part_number"]:
        errors.append("FAIL: part_number does not match expected.")
    if type(obj["overall"]) is not str or obj["overall"] != exp["overall"]:
        errors.append("FAIL: overall does not match expected.")
    got = obj["results"]
    want = exp["results"]
    if type(got) is not list or len(got) != len(want):
        errors.append("FAIL: results length does not match expected.")
        return errors
    for i, (g, w) in enumerate(zip(got, want)):
        if type(g) is not dict:
            errors.append(f"FAIL: results[{i}] is not an object.")
            continue
        if type(g.get("feature_name")) is not str or g.get("feature_name") != w["feature_name"]:
            errors.append(f"FAIL: results[{i}].feature_name does not match expected.")
        if type(g.get("status")) is not str or g.get("status") != w["status"]:
            errors.append(f"FAIL: results[{i}].status does not match expected.")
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
