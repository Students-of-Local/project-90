#!/usr/bin/env python3
"""Two-layer checker for s0170 (objective results report)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

STATUSES = {"achieved", "missed"}
OVERALL = {"all_achieved", "partially_achieved", "none_achieved"}
TOL = 1e-6


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output bare JSON."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Top-level value must be a JSON object."]
    return obj, []


def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if set(obj.keys()) != {"report_period", "objectives", "overall_status"}:
        fixes.append("FIX: Top-level keys must be exactly report_period, objectives, overall_status.")
    if not isinstance(obj.get("report_period"), str):
        fixes.append("FIX: report_period must be a string.")
    objs = obj.get("objectives")
    if not isinstance(objs, list):
        fixes.append("FIX: objectives must be an array.")
    else:
        for i, o in enumerate(objs):
            if not isinstance(o, dict) or set(o.keys()) != {"objective", "target", "actual", "variance", "status"}:
                fixes.append(f"FIX: objectives[{i}] must have exactly objective, target, actual, variance, status.")
                continue
            for k in ("target", "actual", "variance"):
                if not _is_num(o[k]):
                    fixes.append(f"FIX: objectives[{i}].{k} must be a number.")
            if o.get("status") not in STATUSES:
                fixes.append(f"FIX: objectives[{i}].status must be achieved or missed.")
    if obj.get("overall_status") not in OVERALL:
        fixes.append("FIX: overall_status must be all_achieved, partially_achieved, or none_achieved.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj, _ = _parse(output)
    if obj.get("report_period") != exp["report_period"]:
        errors.append("FAIL: report_period mismatch.")
    if obj.get("overall_status") != exp["overall_status"]:
        errors.append("FAIL: overall_status mismatch.")
    got = obj.get("objectives", [])
    want = exp["objectives"]
    if len(got) != len(want):
        errors.append("FAIL: objectives count mismatch.")
        return errors
    for i, (g, w) in enumerate(zip(got, want)):
        if g.get("objective") != w["objective"]:
            errors.append(f"FAIL: objectives[{i}].objective mismatch.")
        for k in ("target", "actual", "variance"):
            if not _is_num(g.get(k)) or abs(g[k] - w[k]) > TOL:
                errors.append(f"FAIL: objectives[{i}].{k} mismatch.")
        if g.get("status") != w["status"]:
            errors.append(f"FAIL: objectives[{i}].status mismatch.")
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
