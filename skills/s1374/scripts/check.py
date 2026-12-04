#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

POSITIONS = {"top", "middle", "bottom"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict) or set(obj) != {"page", "blocks"}:
        return ["FIX: Top-level object must have exactly keys page and blocks."]
    if not isinstance(obj["page"], str):
        fixes.append("FIX: page must be a string.")
    if not isinstance(obj["blocks"], list):
        fixes.append("FIX: blocks must be an array.")
        return fixes
    for i, b in enumerate(obj["blocks"]):
        if not isinstance(b, dict) or set(b) != {"block", "final_size_pt", "position"}:
            fixes.append(f"FIX: blocks[{i}] must have exactly block, final_size_pt, position.")
            continue
        if not isinstance(b["block"], str):
            fixes.append(f"FIX: blocks[{i}].block must be a string.")
        v = b["final_size_pt"]
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            fixes.append(f"FIX: blocks[{i}].final_size_pt must be a number.")
        if b["position"] not in POSITIONS:
            fixes.append(f"FIX: blocks[{i}].position must be top, middle, or bottom.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj["page"] != exp["page"]:
        errors.append("FAIL: page differs.")
    if len(obj["blocks"]) != len(exp["blocks"]):
        errors.append("FAIL: block count differs.")
        return errors
    for i, (got, want) in enumerate(zip(obj["blocks"], exp["blocks"])):
        if got["block"] != want["block"]:
            errors.append(f"FAIL: blocks[{i}].block differs.")
        if not math.isclose(float(got["final_size_pt"]), float(want["final_size_pt"]), rel_tol=0, abs_tol=0.0005):
            errors.append(f"FAIL: blocks[{i}].final_size_pt differs.")
        if got["position"] != want["position"]:
            errors.append(f"FAIL: blocks[{i}].position differs.")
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
