#!/usr/bin/env python3
"""Two-layer checker for s0723."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUS = {"within", "above", "below"}
OUTCOME = {"regulated", "adjust_required"}
KEYS = [
    "transmission_id",
    "channel",
    "fidelity_status",
    "brightness_status",
    "contrast_status",
    "regulation_outcome",
]


def _parse(output: str):
    try:
        return json.loads(output.strip())
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Unexpected key {k}.")
    for k in ("fidelity_status", "brightness_status", "contrast_status"):
        if obj.get(k) not in STATUS:
            fixes.append(f"FIX: {k} must be within, above or below.")
    if obj.get("regulation_outcome") not in OUTCOME:
        fixes.append("FIX: regulation_outcome must be regulated or adjust_required.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: {k} wrong type.")
        elif obj[k] != exp[k]:
            errors.append(f"FAIL: {k} mismatch.")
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
