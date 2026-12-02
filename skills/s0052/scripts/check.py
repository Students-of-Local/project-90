#!/usr/bin/env python3
"""Two-layer checker for s0052."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"under", "on_plan", "over"}
TOP_KEYS = {"study_name", "total_planned", "total_disbursed", "remaining_balance", "over_budget", "lines"}
LINE_KEYS = {"category", "variance", "status"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception as exc:  # noqa: BLE001
        return None, [f"FIX: Output is not valid JSON ({exc})."]


def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    data, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ["FIX: Top level must be a JSON object."]
    if set(data.keys()) != TOP_KEYS:
        fixes.append("FIX: Top-level keys must be exactly study_name, total_planned, total_disbursed, remaining_balance, over_budget, lines.")
    if not isinstance(data.get("study_name"), str):
        fixes.append("FIX: study_name must be a string.")
    for k in ("total_planned", "total_disbursed", "remaining_balance"):
        if not _is_num(data.get(k)):
            fixes.append(f"FIX: {k} must be a number.")
    if not isinstance(data.get("over_budget"), bool):
        fixes.append("FIX: over_budget must be a boolean true or false.")
    lines = data.get("lines")
    if not isinstance(lines, list):
        fixes.append("FIX: lines must be an array.")
    else:
        for i, ln in enumerate(lines):
            if not isinstance(ln, dict) or set(ln.keys()) != LINE_KEYS:
                fixes.append(f"FIX: lines[{i}] must have exactly category, variance, status.")
                continue
            if ln["status"] not in STATUSES:
                fixes.append(f"FIX: lines[{i}].status must be under, on_plan, or over.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = json.loads(output)
    for k in TOP_KEYS:
        if k == "lines":
            continue
        ev, gv = exp[k], got[k]
        if isinstance(ev, bool) or isinstance(gv, bool):
            if type(ev) is not type(gv) or ev != gv:
                errors.append(f"FAIL: {k} mismatch.")
        elif _is_num(ev):
            if not _is_num(gv) or abs(ev - gv) > 1e-6:
                errors.append(f"FAIL: {k} mismatch.")
        else:
            if type(ev) is not type(gv) or ev != gv:
                errors.append(f"FAIL: {k} mismatch.")
    if len(got["lines"]) != len(exp["lines"]):
        errors.append("FAIL: lines count mismatch.")
    else:
        for i, (e, g) in enumerate(zip(exp["lines"], got["lines"])):
            if e["category"] != g["category"] or e["status"] != g["status"]:
                errors.append(f"FAIL: lines[{i}] category/status mismatch.")
            if not _is_num(g["variance"]) or abs(e["variance"] - g["variance"]) > 1e-6:
                errors.append(f"FAIL: lines[{i}] variance mismatch.")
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
