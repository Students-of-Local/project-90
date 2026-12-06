from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = [
    "client_id",
    "client_name",
    "session_date",
    "service_code",
    "session_duration_minutes",
    "assessment_instrument",
    "score_percent",
    "impairment_level",
    "risk_category",
    "progress_rating",
    "documentation_status",
]


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    trimmed = output.strip()
    if not trimmed:
        fixes.append("FIX: Output is empty.")
        return fixes

    try:
        data = json.loads(trimmed)
    except Exception as e:
        fixes.append(f"FIX: Output is not valid JSON: {e}")
        return fixes

    if not isinstance(data, dict):
        fixes.append("FIX: Output must be a JSON object.")
        return fixes

    for k in REQUIRED_KEYS:
        if k not in data:
            fixes.append(f"FIX: Missing required field '{k}'.")

    extra_keys = set(data.keys()) - set(REQUIRED_KEYS)
    if extra_keys:
        fixes.append(f"FIX: Extra unexpected fields: {sorted(extra_keys)}")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    try:
        actual = json.loads(output.strip())
    except Exception as e:
        return [f"FAIL: JSON parse error: {e}"]

    expected = case["expected"]

    for key in REQUIRED_KEYS:
        if key not in actual:
            return [f"FAIL: Missing key '{key}'."]
        exp_val = expected[key]
        act_val = actual[key]

        # Strict type checking
        if isinstance(exp_val, bool):
            if not isinstance(act_val, bool) or act_val != exp_val:
                return [f"FAIL: Field '{key}' expected boolean {exp_val}, got {act_val} ({type(act_val)})"]
        elif isinstance(exp_val, int) and not isinstance(exp_val, bool):
            if isinstance(act_val, float):
                if not act_val.is_integer():
                    return [f"FAIL: Field '{key}' expected int {exp_val}, got float {act_val}"]
                if int(act_val) != exp_val:
                    return [f"FAIL: Field '{key}' expected int {exp_val}, got {act_val}"]
            elif isinstance(act_val, int) and not isinstance(act_val, bool):
                if act_val != exp_val:
                    return [f"FAIL: Field '{key}' expected int {exp_val}, got {act_val}"]
            else:
                return [f"FAIL: Field '{key}' expected int, got {type(act_val).__name__}"]
        elif isinstance(exp_val, float):
            if not isinstance(act_val, (int, float)) or isinstance(act_val, bool):
                return [f"FAIL: Field '{key}' expected number, got {type(act_val).__name__}"]
            if not math.isclose(float(act_val), float(exp_val), rel_tol=1e-5, abs_tol=1e-5):
                return [f"FAIL: Field '{key}' expected {exp_val}, got {act_val}"]
        elif isinstance(exp_val, str):
            if not isinstance(act_val, str):
                return [f"FAIL: Field '{key}' expected str, got {type(act_val).__name__}"]
            if act_val != exp_val:
                return [f"FAIL: Field '{key}' expected '{exp_val}', got '{act_val}'"]
        else:
            if act_val != exp_val:
                return [f"FAIL: Field '{key}' mismatch"]

    return []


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
