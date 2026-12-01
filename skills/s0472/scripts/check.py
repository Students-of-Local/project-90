#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED = ["ok", "fault", "pending"]


def _parse(output: str):
    try:
        return json.loads(output), []
    except Exception:
        return None, ["FIX: Output must be a single valid JSON object with no fences or prose."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in ("report_title", "total", "chart"):
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    if set(obj) - {"report_title", "total", "chart"}:
        fixes.append("FIX: Remove keys outside report_title, total, chart.")
    if not isinstance(obj.get("chart"), list):
        fixes.append("FIX: chart must be a list.")
        return fixes
    s = 0
    for e in obj["chart"]:
        if not isinstance(e, dict) or e.get("category") not in ALLOWED:
            fixes.append("FIX: Each chart category must be ok, fault or pending.")
            continue
        if not isinstance(e.get("count"), int) or isinstance(e.get("count"), bool):
            fixes.append("FIX: count must be an integer.")
            continue
        s += e["count"]
    if isinstance(obj.get("total"), int) and not isinstance(obj.get("total"), bool) and s != obj["total"]:
        fixes.append("FIX: total must equal the sum of chart counts.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj.get("report_title")) is not str or obj["report_title"] != exp["report_title"]:
        errors.append("FAIL: report_title mismatch.")
    if type(obj.get("total")) is not int or obj["total"] != exp["total"]:
        errors.append("FAIL: total mismatch.")
    if type(obj.get("chart")) is not list or len(obj["chart"]) != len(exp["chart"]):
        errors.append("FAIL: chart length mismatch.")
        return errors
    for got, want in zip(obj["chart"], exp["chart"]):
        if type(got) is not dict or set(got) != {"category", "count", "percent"}:
            errors.append("FAIL: chart entry keys mismatch.")
            continue
        if got["category"] != want["category"] or type(got["category"]) is not str:
            errors.append("FAIL: category mismatch.")
        if type(got["count"]) is not int or got["count"] != want["count"]:
            errors.append("FAIL: count mismatch.")
        if type(got["percent"]) not in (int, float) or abs(got["percent"] - want["percent"]) > 0.005:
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
