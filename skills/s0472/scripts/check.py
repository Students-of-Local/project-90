#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["report_title", "sample_count", "mean_value", "max_value", "min_value", "unit", "chart_type", "chart_series_label"]
UNITS = {"V", "A", "ohm", "W"}
CHARTS = {"bar", "line", "pie"}


def _parse(output: str) -> dict[str, Any] | None:
    try:
        obj = json.loads(output)
    except Exception:
        return None
    return obj if isinstance(obj, dict) else None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output must be a single JSON object."]
    for k in REQUIRED:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    extra = set(obj) - set(REQUIRED)
    if extra:
        fixes.append(f"FIX: Remove extra keys {sorted(extra)}.")
    if obj.get("unit") not in UNITS:
        fixes.append("FIX: unit must be one of V, A, ohm, W.")
    if obj.get("chart_type") not in CHARTS:
        fixes.append("FIX: chart_type must be bar, line, or pie.")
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
            if ev != ov or type(ev) is not type(ov):
                errors.append(f"FAIL: {k} differs.")
        elif isinstance(ev, (int, float)):
            if not isinstance(ov, (int, float)) or isinstance(ov, bool):
                errors.append(f"FAIL: {k} wrong type.")
            elif abs(float(ev) - float(ov)) > 1e-3:
                errors.append(f"FAIL: {k} numeric mismatch.")
        elif isinstance(ev, str):
            if not isinstance(ov, str) or ev != ov:
                errors.append(f"FAIL: {k} differs.")
        elif ev != ov:
            errors.append(f"FAIL: {k} differs.")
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
