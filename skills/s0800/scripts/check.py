#!/usr/bin/env python3
"""Two-layer checker for s0800."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["addressee", "patient_ref", "study_type", "study_date", "results", "overall_impression"]
STATUS = {"normal", "abnormal", "borderline"}
IMPRESSION = {"normal", "abnormal", "inconclusive"}


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as e:
        return None, f"FIX: Output is not valid JSON ({e}). Return only the JSON object."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict) or list(obj.keys()) != KEYS:
        fixes.append("FIX: Output must be one object with exactly the keys in the required order.")
        return fixes
    if not isinstance(obj["results"], list):
        fixes.append("FIX: results must be an array.")
    else:
        for r in obj["results"]:
            if not isinstance(r, dict) or set(r.keys()) != {"name", "value", "unit", "status"}:
                fixes.append("FIX: each result needs exactly name, value, unit, status.")
                break
            if isinstance(r["value"], bool) or not isinstance(r["value"], (int, float)):
                fixes.append("FIX: result value must be a number.")
                break
            if r["status"] not in STATUS:
                fixes.append("FIX: result status must be normal, abnormal, or borderline.")
                break
    if obj["overall_impression"] not in IMPRESSION:
        fixes.append("FIX: overall_impression must be normal, abnormal, or inconclusive.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output.strip())
    for k in KEYS:
        if k == "results":
            continue
        if type(obj[k]) is not type(exp[k]) or obj[k] != exp[k]:
            errors.append(f"FAIL: {k} mismatch.")
    if len(obj["results"]) != len(exp["results"]):
        errors.append("FAIL: results length mismatch.")
    else:
        for got, want in zip(obj["results"], exp["results"]):
            for k in ("name", "unit", "status"):
                if type(got[k]) is not type(want[k]) or got[k] != want[k]:
                    errors.append(f"FAIL: result {k} mismatch.")
            if type(got["value"]) is not type(want["value"]) or abs(got["value"] - want["value"]) > 1e-9:
                errors.append("FAIL: result value mismatch.")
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
