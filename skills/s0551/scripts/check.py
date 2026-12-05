#!/usr/bin/env python3
"""Two-layer checker for s0551."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

STATUS = {"corrected", "no_correction_needed"}
BANDS = {"B1", "B2", "B3", "B4"}


def _type_ok(val: Any, want: str) -> bool:
    if want == "number":
        return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val)
    if want == "string":
        return isinstance(val, str)
    return True


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-6


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    try:
        obj = json.loads(output)
    except Exception:
        return ["FIX: Output is not valid JSON."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for key in ("sensor", "corrections", "correction_status"):
        if key not in obj:
            fixes.append(f"FIX: Missing key {key}.")
    extra = set(obj) - {"sensor", "corrections", "correction_status"}
    if extra:
        fixes.append(f"FIX: Remove extra keys {sorted(extra)}.")
    if obj.get("correction_status") not in STATUS:
        fixes.append("FIX: correction_status must be corrected or no_correction_needed.")
    corr = obj.get("corrections")
    if not isinstance(corr, list):
        fixes.append("FIX: corrections must be an array.")
    else:
        for i, c in enumerate(corr):
            if not isinstance(c, dict):
                fixes.append(f"FIX: corrections[{i}] must be an object.")
                continue
            if c.get("band") not in BANDS:
                fixes.append(f"FIX: corrections[{i}].band must be B1-B4.")
            for k in ("raw_value", "corrected_value", "skew_offset", "atmospheric_factor"):
                if not _type_ok(c.get(k), "number"):
                    fixes.append(f"FIX: corrections[{i}].{k} must be a finite number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = json.loads(output)
    if got.get("sensor") != exp["sensor"]:
        errors.append("FAIL: sensor mismatch.")
    if got.get("correction_status") != exp["correction_status"]:
        errors.append("FAIL: correction_status mismatch.")
    if len(got.get("corrections", [])) != len(exp["corrections"]):
        errors.append("FAIL: corrections length mismatch.")
        return errors
    for i, (g, e) in enumerate(zip(got["corrections"], exp["corrections"])):
        if g.get("band") != e["band"]:
            errors.append(f"FAIL: corrections[{i}].band mismatch.")
        for k in ("raw_value", "corrected_value", "skew_offset", "atmospheric_factor"):
            if not _type_ok(g.get(k), "number") or not _close(float(g[k]), float(e[k])):
                errors.append(f"FAIL: corrections[{i}].{k} mismatch.")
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
