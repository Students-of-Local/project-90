#!/usr/bin/env python3
"""Two-layer checker for s0528."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

ORDER = ["responded", "declined", "unreachable"]
SUMMARY = "Response rate was computed from the packet counts."


def _parse(output: str):
    try:
        return json.loads(output), None
    except (json.JSONDecodeError, TypeError) as e:
        return None, f"FIX: Output is not valid JSON ({e})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for key in ("title", "table", "summary"):
        if key not in obj:
            fixes.append(f"FIX: Missing key '{key}'.")
    if set(obj) - {"title", "table", "summary"}:
        fixes.append("FIX: Remove keys not in the schema.")
    table = obj.get("table")
    if isinstance(table, list):
        cats = [r.get("category") if isinstance(r, dict) else None for r in table]
        if cats != ORDER:
            fixes.append("FIX: table must have rows responded, declined, unreachable in that order.")
    else:
        fixes.append("FIX: table must be an array.")
    if obj.get("summary") != SUMMARY:
        fixes.append("FIX: summary must be the fixed sentence.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj["title"]) is not str or obj["title"] != exp["title"]:
        errors.append("FAIL: title mismatch.")
    if type(obj["table"]) is not list or len(obj["table"]) != len(exp["table"]):
        errors.append("FAIL: table length mismatch.")
        return errors
    for got, want in zip(obj["table"], exp["table"]):
        if type(got) is not dict or set(got) != {"category", "count", "percent"}:
            errors.append("FAIL: row keys mismatch.")
            continue
        if type(got["category"]) is not str or got["category"] != want["category"]:
            errors.append("FAIL: category mismatch.")
        if type(got["count"]) is not int or got["count"] != want["count"]:
            errors.append("FAIL: count mismatch.")
        g, w = got["percent"], want["percent"]
        if type(g) not in (int, float) or type(g) is bool or not math.isclose(g, w, abs_tol=0.05):
            errors.append("FAIL: percent mismatch.")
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
