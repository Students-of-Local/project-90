#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

DATE_RE_PARTS = (4, 7, 10)


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc.__class__.__name__})."


def _is_date(s: Any) -> bool:
    if not isinstance(s, str) or len(s) != 10 or s[4] != "-" or s[7] != "-":
        return False
    return s[:4].isdigit() and s[5:7].isdigit() and s[8:10].isdigit()


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object."]
    required = ["measurement_set", "unit", "reporting_date", "count", "mean", "minimum", "maximum", "chart"]
    for k in required:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    for k in obj:
        if k not in required:
            fixes.append(f"FIX: Remove extra key {k}.")
    if fixes:
        return fixes
    if not _is_date(obj["reporting_date"]):
        fixes.append("FIX: reporting_date must be YYYY-MM-DD.")
    if not isinstance(obj["count"], int) or isinstance(obj["count"], bool):
        fixes.append("FIX: count must be an integer.")
    chart = obj["chart"]
    if not isinstance(chart, dict) or chart.get("type") != "bar":
        fixes.append("FIX: chart.type must be \"bar\".")
    if isinstance(chart, dict) and chart.get("x_label") != "Reading index":
        fixes.append("FIX: chart.x_label must be \"Reading index\".")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for key in ("measurement_set", "unit", "reporting_date"):
        if type(obj[key]) is not str or obj[key] != exp[key]:
            errors.append(f"FAIL: {key} mismatch.")
    if type(obj["count"]) is not int or obj["count"] != exp["count"]:
        errors.append("FAIL: count mismatch.")
    for key in ("mean", "minimum", "maximum"):
        v = obj[key]
        if type(v) not in (int, float) or not math.isclose(float(v), float(exp[key]), rel_tol=0, abs_tol=1e-9):
            errors.append(f"FAIL: {key} mismatch.")
    chart = obj["chart"]
    ec = exp["chart"]
    if chart.get("y_label") != ec["y_label"]:
        errors.append("FAIL: chart.y_label mismatch.")
    vals = chart.get("values")
    if not isinstance(vals, list) or len(vals) != len(ec["values"]):
        errors.append("FAIL: chart.values length mismatch.")
    else:
        for a, b in zip(vals, ec["values"]):
            if type(a) not in (int, float) or not math.isclose(float(a), float(b), rel_tol=0, abs_tol=1e-9):
                errors.append("FAIL: chart.values mismatch.")
                break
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
