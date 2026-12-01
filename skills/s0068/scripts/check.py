#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["store", "period", "exception_count", "discrepancy_total", "adherence"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc}). Return one JSON object only."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    extra = set(obj) - set(KEYS)
    missing = set(KEYS) - set(obj)
    if missing:
        fixes.append(f"FIX: Missing keys: {sorted(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    if "exception_count" in obj and (type(obj["exception_count"]) is not int):
        fixes.append("FIX: exception_count must be an integer.")
    if "discrepancy_total" in obj and (type(obj["discrepancy_total"]) not in (int, float)):
        fixes.append("FIX: discrepancy_total must be a number.")
    if "adherence" in obj and obj["adherence"] not in ("adherent", "non_adherent"):
        fixes.append("FIX: adherence must be \"adherent\" or \"non_adherent\".")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for key in KEYS:
        ev, ov = exp[key], obj[key]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {key} has wrong JSON type.")
        elif isinstance(ev, float):
            if abs(ev - ov) > 0.004:
                errors.append(f"FAIL: {key} expected {ev}, got {ov}.")
        elif ev != ov:
            errors.append(f"FAIL: {key} expected {ev!r}, got {ov!r}.")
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
