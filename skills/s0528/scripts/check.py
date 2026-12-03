#!/usr/bin/env python3
"""Deterministic checker for skill s0528."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FINDINGS = {"difference_found", "no_difference"}
SUMMARY = "Group means were compared on the outcome measure."


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except json.JSONDecodeError as e:
        return None, [f"FIX: Output is not valid JSON ({e.msg})."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    for k in ("title", "table", "fact_sheet", "report_summary"):
        if k not in obj:
            fixes.append(f"FIX: Missing key `{k}`.")
    if fixes:
        return fixes
    if not isinstance(obj["table"], list):
        fixes.append("FIX: `table` must be an array.")
    else:
        for row in obj["table"]:
            if not isinstance(row, dict) or set(row) != {"group", "n", "mean"}:
                fixes.append("FIX: Each table row needs exactly group, n, mean.")
                break
            if not _is_int(row["n"]):
                fixes.append("FIX: `n` must be an integer.")
                break
            if not _is_num(row["mean"]):
                fixes.append("FIX: `mean` must be a number.")
                break
    fs = obj["fact_sheet"]
    if not isinstance(fs, dict) or set(fs) != {"sample_size", "highest_group", "finding"}:
        fixes.append("FIX: `fact_sheet` needs exactly sample_size, highest_group, finding.")
    elif fs["finding"] not in FINDINGS:
        fixes.append("FIX: `finding` must be difference_found or no_difference.")
    if obj["report_summary"] != SUMMARY:
        fixes.append("FIX: `report_summary` must be the fixed sentence.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj["title"] != exp["title"]:
        errors.append("FAIL: title differs.")
    if len(obj["table"]) != len(exp["table"]):
        errors.append("FAIL: table row count differs.")
    else:
        for got, want in zip(obj["table"], exp["table"]):
            if got["group"] != want["group"]:
                errors.append("FAIL: table group differs.")
                break
            if got["n"] != want["n"] or type(got["n"]) is not int:
                errors.append("FAIL: table n differs.")
                break
            if abs(float(got["mean"]) - float(want["mean"])) > 1e-9:
                errors.append("FAIL: table mean differs.")
                break
    if obj["fact_sheet"] != exp["fact_sheet"]:
        errors.append("FAIL: fact_sheet differs.")
    if obj["report_summary"] != exp["report_summary"]:
        errors.append("FAIL: report_summary differs.")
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
