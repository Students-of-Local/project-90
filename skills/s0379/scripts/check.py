#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STRUCTURES = {"steel_frame", "timber_frame", "concrete_frame", "masonry_bearing"}
KEYS = ["project", "structure_type", "primary_material", "color_finish", "equipment_count", "estimated_cost_usd", "construction_weeks"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    extra = set(obj) - set(KEYS)
    if extra:
        fixes.append(f"FIX: Remove extra keys {sorted(extra)}.")
    if obj.get("structure_type") not in STRUCTURES:
        fixes.append("FIX: structure_type must be one of the four allowed values.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if ev != ov or type(ev) is not type(ov):
                errors.append(f"FAIL: {k} mismatch.")
        elif isinstance(ev, int):
            if not (isinstance(ov, int) and not isinstance(ov, bool)) or ev != ov:
                errors.append(f"FAIL: {k} mismatch.")
        elif isinstance(ev, str):
            if not isinstance(ov, str) or ev != ov:
                errors.append(f"FAIL: {k} mismatch.")
        else:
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
