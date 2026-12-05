#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = ["variant_id", "minor_allele_freq_cases", "minor_allele_freq_controls", "odds_ratio", "ci_lower", "ci_upper", "chi_square", "significant_at_0_05"]
NUMERIC = ["minor_allele_freq_cases", "minor_allele_freq_controls", "odds_ratio", "ci_lower", "ci_upper", "chi_square"]


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception:
        return None, ["FIX: Output must be a single JSON object."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    fixes = []
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    for k in NUMERIC:
        if k in obj and (isinstance(obj[k], bool) or not isinstance(obj[k], (int, float))):
            fixes.append(f"FIX: {k} must be a number.")
    if obj.get("significant_at_0_05") not in ("yes", "no"):
        fixes.append("FIX: significant_at_0_05 must be \"yes\" or \"no\".")
    return fixes


def _close(a: Any, b: Any, tol: float = 1e-3) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return math.isclose(float(a), float(b), rel_tol=0.0, abs_tol=tol)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if set(obj.keys()) != set(exp.keys()):
        return ["FAIL: keys differ from expected."]
    if obj["variant_id"] != exp["variant_id"]:
        errors.append("FAIL: variant_id differs.")
    for k in NUMERIC:
        if not _close(obj[k], exp[k]):
            errors.append(f"FAIL: {k} differs.")
    if obj["significant_at_0_05"] != exp["significant_at_0_05"]:
        errors.append("FAIL: significant_at_0_05 differs.")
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
