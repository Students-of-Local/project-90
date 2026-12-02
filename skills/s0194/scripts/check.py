#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DATE_FIELD = "send_date"


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg}). Return only the JSON object."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    for key in ("salutation", "gift_summary", "send_date", "delivery_method", "signature"):
        if key not in obj:
            fixes.append(f"FIX: Missing key '{key}'.")
    if not fixes and not isinstance(obj["signature"], dict):
        fixes.append("FIX: 'signature' must be an object with name and title.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for key, value in exp.items():
        if key not in obj:
            errors.append(f"FAIL: missing key {key}")
            continue
        got = obj[key]
        if type(got) is not type(value):
            errors.append(f"FAIL: {key} has wrong JSON type")
            continue
        if isinstance(value, float):
            if abs(got - value) > 1e-9:
                errors.append(f"FAIL: {key} value mismatch")
        elif got != value:
            errors.append(f"FAIL: {key} value mismatch")
    extra = set(obj) - set(exp)
    if extra:
        errors.append(f"FAIL: unexpected keys {sorted(extra)}")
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
