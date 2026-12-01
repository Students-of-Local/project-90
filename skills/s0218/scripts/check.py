#!/usr/bin/env python3
"""Two-layer checker for s0218: milestone status summary."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ALLOWED_STATUS = {"on_track", "late", "complete", "at_risk"}
ALLOWED_OVERALL = {"on_track", "at_risk", "late"}
TOP_KEYS = ["milestones", "overall_status", "late_count"]
MS_KEYS = ["name", "status", "days_late"]


def _parse_json(output: str) -> tuple[Any, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output a bare JSON object."]
    try:
        return json.loads(text), []
    except json.JSONDecodeError:
        return None, ["FIX: Output must be valid JSON only."]


def _shape_errors(obj: Any) -> list[str]:
    errs: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    if list(obj.keys()) != TOP_KEYS:
        errs.append("FIX: Top-level keys must be exactly milestones, overall_status, late_count in that order.")
    if not isinstance(obj.get("milestones"), list):
        errs.append("FIX: milestones must be an array.")
        return errs
    for i, m in enumerate(obj["milestones"]):
        if not isinstance(m, dict) or list(m.keys()) != MS_KEYS:
            errs.append(f"FIX: milestones[{i}] must have exactly keys name, status, days_late.")
            continue
        if not isinstance(m["name"], str):
            errs.append(f"FIX: milestones[{i}].name must be a string.")
        if not isinstance(m["status"], str) or m["status"] not in ALLOWED_STATUS:
            errs.append(f"FIX: milestones[{i}].status must be one of {sorted(ALLOWED_STATUS)}.")
        if type(m["days_late"]) is not int or m["days_late"] < 0:
            errs.append(f"FIX: milestones[{i}].days_late must be a non-negative integer.")
    if not isinstance(obj.get("overall_status"), str) or obj["overall_status"] not in ALLOWED_OVERALL:
        errs.append(f"FIX: overall_status must be one of {sorted(ALLOWED_OVERALL)}.")
    if type(obj.get("late_count")) is not int:
        errs.append("FIX: late_count must be an integer.")
    return errs


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, errs = _parse_json(output)
    if errs:
        return errs
    return _shape_errors(obj)


def _canon(obj: Any) -> Any:
    return json.loads(json.dumps(obj, sort_keys=False))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got = json.loads(output.strip())
    exp = case["expected"]
    if list(got.keys()) != list(exp.keys()):
        return ["FAIL: top-level keys differ from expected."]
    if len(got["milestones"]) != len(exp["milestones"]):
        return ["FAIL: milestone count differs."]
    for i, (g, e) in enumerate(zip(got["milestones"], exp["milestones"])):
        for k in MS_KEYS:
            if type(g[k]) is not type(e[k]):
                return [f"FAIL: milestones[{i}].{k} has wrong JSON type."]
            if g[k] != e[k]:
                return [f"FAIL: milestones[{i}].{k} expected {e[k]!r}, got {g[k]!r}."]
    for k in ["overall_status", "late_count"]:
        if type(got[k]) is not type(exp[k]):
            return [f"FAIL: {k} has wrong JSON type."]
        if got[k] != exp[k]:
            return [f"FAIL: {k} expected {exp[k]!r}, got {got[k]!r}."]
    return []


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
