#!/usr/bin/env python3
"""Deterministic two-layer checker for s0750."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        fixes.append("FIX: Output is empty.")
        return fixes
    obj = _parse(output.strip())
    if not isinstance(obj, dict) or set(obj.keys()) != {"errors"}:
        fixes.append('FIX: Output must be a JSON object with only the key "errors".')
        return fixes
    if not isinstance(obj["errors"], list):
        fixes.append('FIX: "errors" must be a list.')
        return fixes
    for i, item in enumerate(obj["errors"]):
        if not isinstance(item, dict) or set(item.keys()) != {"misspelled", "correct"}:
            fixes.append(f'FIX: errors[{i}] must have exactly the keys "misspelled" and "correct".')
        elif not isinstance(item["misspelled"], str) or not isinstance(item["correct"], str):
            fixes.append(f"FIX: errors[{i}] values must be strings.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output.strip())
    exp = case["expected"]
    got_list = obj["errors"]
    exp_list = exp["errors"]
    if len(got_list) != len(exp_list):
        errors.append(f"FAIL: expected {len(exp_list)} errors, got {len(got_list)}.")
        return errors
    for i, (g, e) in enumerate(zip(got_list, exp_list)):
        for k in ("misspelled", "correct"):
            if type(g[k]) is not type(e[k]) or g[k] != e[k]:
                errors.append(f"FAIL: errors[{i}].{k} mismatch.")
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
