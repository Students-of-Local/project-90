#!/usr/bin/env python3
"""Two-layer checker for s1370 (welding machine settings)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

FIELDS = ["work_order", "part_name", "amperage_a", "voltage_v", "travel_mm_per_min", "gas_flow_lpm"]
NUM_FIELDS = {"amperage_a", "voltage_v", "travel_mm_per_min", "gas_flow_lpm"}
TEXT_FIELDS = {"work_order", "part_name"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output one JSON object only."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Top level must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes = []
    for k in FIELDS:
        if k not in obj:
            fixes.append(f"FIX: Missing field `{k}`.")
    for k in obj:
        if k not in FIELDS:
            fixes.append(f"FIX: Remove unknown field `{k}`.")
    for k in NUM_FIELDS:
        v = obj.get(k)
        if k in obj and (not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v)):
            fixes.append(f"FIX: `{k}` must be a finite JSON number.")
    for k in TEXT_FIELDS:
        if k in obj and not isinstance(obj[k], str):
            fixes.append(f"FIX: `{k}` must be a string copied exactly from the input.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in FIELDS:
        e, g = exp[k], obj[k]
        if k in NUM_FIELDS:
            if not isinstance(g, (int, float)) or isinstance(g, bool):
                errors.append(f"FAIL: `{k}` wrong type.")
            elif abs(float(g) - float(e)) > 0.005:
                errors.append(f"FAIL: `{k}` expected {e}, got {g}.")
        else:
            if not isinstance(g, str) or g != e:
                errors.append(f"FAIL: `{k}` expected {e!r}, got {g!r}.")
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
