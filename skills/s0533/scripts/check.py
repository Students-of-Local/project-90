#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FLOAT_TOL = 1e-3


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception as exc:
        return None, [f"FIX: Output is not valid JSON ({exc}). Return one JSON object only."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, errs = _parse(output)
    if errs:
        return errs
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    fixes: list[str] = []
    for key in ("dataset_type", "sample_count", "feature_count", "group_sizes", "mean_quality_score", "quality_status"):
        if key not in obj:
            fixes.append(f"FIX: Missing required field {key}.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for key in ("dataset_type", "sample_count", "feature_count", "group_sizes", "mean_quality_score", "quality_status"):
        if key not in obj:
            errors.append(f"FAIL: Missing {key}.")
            continue
        if key == "mean_quality_score":
            if isinstance(obj[key], bool) or not isinstance(obj[key], (int, float)):
                errors.append("FAIL: mean_quality_score must be a number.")
            elif abs(float(obj[key]) - float(exp[key])) > FLOAT_TOL:
                errors.append(f"FAIL: mean_quality_score {obj[key]} != {exp[key]}.")
        elif key in ("sample_count", "feature_count"):
            if isinstance(obj[key], bool) or not isinstance(obj[key], int):
                errors.append(f"FAIL: {key} must be an integer.")
            elif obj[key] != exp[key]:
                errors.append(f"FAIL: {key} {obj[key]} != {exp[key]}.")
        elif obj[key] != exp[key]:
            errors.append(f"FAIL: {key} {obj[key]!r} != {exp[key]!r}.")
    if not errors and obj.keys() != {"dataset_type", "sample_count", "feature_count", "group_sizes", "mean_quality_score", "quality_status"}:
        errors.append("FAIL: Unexpected extra keys.")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case.get("input"), output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
