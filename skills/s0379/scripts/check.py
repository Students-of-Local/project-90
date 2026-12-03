#!/usr/bin/env python3
"""Two-layer checker for s0379."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["project", "design", "structure", "materials", "color", "equipment", "estimated_cost_usd", "construction_weeks"]


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object with no fences or prose."]
    for k in REQUIRED:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    extra = set(obj) - set(REQUIRED)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    if isinstance(obj.get("estimated_cost_usd"), bool) or not isinstance(obj.get("estimated_cost_usd"), (int, float)):
        fixes.append("FIX: estimated_cost_usd must be a number, not a string.")
    if isinstance(obj.get("construction_weeks"), bool) or not isinstance(obj.get("construction_weeks"), int):
        fixes.append("FIX: construction_weeks must be an integer.")
    if not isinstance(obj.get("materials"), list):
        fixes.append("FIX: materials must be a list of objects.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for k in REQUIRED:
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if ev is not ov:
                errors.append(f"FAIL: {k} mismatch.")
            continue
        if isinstance(ev, (int, float)):
            if not isinstance(ov, (int, float)) or abs(float(ev) - float(ov)) > 1e-6:
                errors.append(f"FAIL: {k} numeric mismatch.")
            continue
        if ev != ov:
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
