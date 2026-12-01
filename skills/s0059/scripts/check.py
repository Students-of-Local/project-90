#!/usr/bin/env python3
"""Two-layer checker for s0059: water monitoring summary."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

VALID_METRICS = {"use", "demand", "quality"}
VALID_UNITS = {"mgd", "mg/L", "NTU"}
VALID_STATUS = {"within_limit", "exceeds_limit"}
KEYS = ["area", "metric", "reading", "unit", "status"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output raw JSON only."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Top-level value must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    extra = set(obj) - set(KEYS)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    if fixes:
        return fixes
    if obj["metric"] not in VALID_METRICS:
        fixes.append("FIX: metric must be one of use, demand, quality.")
    if obj["unit"] not in VALID_UNITS:
        fixes.append("FIX: unit must be one of mgd, mg/L, NTU.")
    if obj["status"] not in VALID_STATUS:
        fixes.append("FIX: status must be within_limit or exceeds_limit.")
    if not isinstance(obj["reading"], (int, float)) or isinstance(obj["reading"], bool):
        fixes.append("FIX: reading must be a JSON number, not a string.")
    if not isinstance(obj["area"], str):
        fixes.append("FIX: area must be a string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        ev, gv = exp[k], obj[k]
        if type(ev) is not type(gv):
            errors.append(f"FAIL: {k} type mismatch.")
            continue
        if isinstance(ev, float):
            tol = 0.0005
            if not math.isfinite(gv) or abs(gv - ev) > tol:
                errors.append(f"FAIL: {k} expected {ev}, got {gv}.")
        elif ev != gv:
            errors.append(f"FAIL: {k} expected {ev!r}, got {gv!r}.")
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
