#!/usr/bin/env python3
"""Two-layer checker for skill s0537."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = ["study", "allelic_odds_ratio", "ci_low", "ci_high", "hwe_p_value_within_limit"]


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as e:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({e})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if list(obj.keys()) != KEYS:
        fixes.append(f"FIX: Keys must be exactly {KEYS} in that order.")
    for k in ("allelic_odds_ratio", "ci_low", "ci_high"):
        if not isinstance(obj.get(k), (int, float)) or isinstance(obj.get(k), bool):
            fixes.append(f"FIX: {k} must be a number.")
    if obj.get("hwe_p_value_within_limit") not in ("yes", "no"):
        fixes.append("FIX: hwe_p_value_within_limit must be \"yes\" or \"no\".")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if obj["study"] != exp["study"]:
        errors.append("FAIL: study mismatch.")
    if obj["hwe_p_value_within_limit"] != exp["hwe_p_value_within_limit"]:
        errors.append("FAIL: HWE within-limit flag mismatch.")
    for k in ("allelic_odds_ratio", "ci_low", "ci_high"):
        if not math.isclose(float(obj[k]), float(exp[k]), abs_tol=0.0005):
            errors.append(f"FAIL: {k} outside tolerance.")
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
