#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FIELDS = ["study", "items_completed", "items_total", "on_time_rate_pct", "queries_open", "quality_status", "productivity_status"]


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    fixes = []
    for k in FIELDS:
        if k not in obj:
            fixes.append(f"FIX: Missing field {k}.")
    for k in ("items_completed", "items_total", "queries_open"):
        if k in obj and (type(obj[k]) is not int):
            fixes.append(f"FIX: {k} must be an integer.")
    if "on_time_rate_pct" in obj and type(obj["on_time_rate_pct"]) not in (int, float):
        fixes.append("FIX: on_time_rate_pct must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for k in FIELDS:
        ev, gv = exp[k], obj[k]
        if type(ev) is not type(gv):
            errors.append(f"FAIL: {k} wrong type.")
        elif isinstance(ev, float):
            if abs(ev - gv) > 0.05:
                errors.append(f"FAIL: {k} differs.")
        elif ev != gv:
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
