#!/usr/bin/env python3
"""Two-layer checker for s0170.

Layer 1 (check_runtime): sees only case["input"] and the candidate output.
Layer 2 (check_grade): adds comparison against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED_STATUS = {"met", "partially_met", "not_met", "not_reported"}
TOLERANCE = 1e-9


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception:
        return None, ["FIX: Output must be a single valid JSON object with no fences or extra text."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data, errs = _parse(output)
    if errs:
        return errs
    if not isinstance(data, dict):
        return ["FIX: Top-level value must be a JSON object."]
    for key in ("report_title", "objectives", "overall_summary"):
        if key not in data:
            fixes.append(f"FIX: Missing required field '{key}'.")
    if not isinstance(data.get("report_title"), str):
        fixes.append("FIX: 'report_title' must be a string.")
    if not isinstance(data.get("overall_summary"), str):
        fixes.append("FIX: 'overall_summary' must be a string.")
    objs = data.get("objectives")
    if not isinstance(objs, list):
        fixes.append("FIX: 'objectives' must be an array.")
    else:
        for i, o in enumerate(objs):
            if not isinstance(o, dict):
                fixes.append(f"FIX: objectives[{i}] must be an object.")
                continue
            for k in ("objective", "status", "result"):
                if k not in o or not isinstance(o[k], str):
                    fixes.append(f"FIX: objectives[{i}].{k} must be a string.")
            if isinstance(o.get("status"), str) and o["status"] not in ALLOWED_STATUS:
                fixes.append(f"FIX: objectives[{i}].status must be one of met, partially_met, not_met, not_reported.")
    return fixes


def _same_value(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, bool) or a is None:
        return a == b
    if isinstance(a, (int, float)):
        return abs(float(a) - float(b)) <= TOLERANCE
    if isinstance(a, str):
        return a.strip() == b.strip()
    if isinstance(a, list):
        return len(a) == len(b) and all(_same_value(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return set(a) == set(b) and all(_same_value(a[k], b[k]) for k in a)
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    expected = case["expected"]
    for key in ("report_title", "objectives", "overall_summary"):
        if not _same_value(data[key], expected[key]):
            errors.append(f"FAIL: field '{key}' does not match expected value.")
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
