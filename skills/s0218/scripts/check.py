#!/usr/bin/env python3
"""Two-layer checker for s0218: milestone status and deliverable completion."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"on_time", "late", "pending"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except (json.JSONDecodeError, TypeError) as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def _shape_fixes(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    for key in ("project_name", "as_of_date", "milestones"):
        if key not in obj:
            fixes.append(f"FIX: Missing key {key}.")
    if set(obj.keys()) - {"project_name", "as_of_date", "milestones"}:
        fixes.append("FIX: Remove extra top-level keys.")
    if not isinstance(obj.get("milestones"), list):
        fixes.append("FIX: milestones must be an array.")
        return fixes
    for i, m in enumerate(obj["milestones"]):
        if not isinstance(m, dict):
            fixes.append(f"FIX: milestones[{i}] must be an object.")
            continue
        if m.get("status") not in STATUSES:
            fixes.append(f"FIX: milestones[{i}].status must be on_time, late, or pending.")
        if not isinstance(m.get("deliverable_complete"), bool):
            fixes.append(f"FIX: milestones[{i}].deliverable_complete must be a JSON boolean.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    return _shape_fixes(obj)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj["project_name"]) is not str or obj["project_name"] != exp["project_name"]:
        errors.append("FAIL: project_name mismatch.")
    if type(obj["as_of_date"]) is not str or obj["as_of_date"] != exp["as_of_date"]:
        errors.append("FAIL: as_of_date mismatch.")
    got = obj["milestones"]
    want = exp["milestones"]
    if len(got) != len(want):
        errors.append("FAIL: milestone count mismatch.")
        return errors
    for i, (g, w) in enumerate(zip(got, want)):
        if type(g.get("milestone_name")) is not str or g.get("milestone_name") != w["milestone_name"]:
            errors.append(f"FAIL: milestones[{i}].milestone_name mismatch.")
        if g.get("status") != w["status"]:
            errors.append(f"FAIL: milestones[{i}].status mismatch.")
        if type(g.get("deliverable_name")) is not str or g.get("deliverable_name") != w["deliverable_name"]:
            errors.append(f"FAIL: milestones[{i}].deliverable_name mismatch.")
        if type(g.get("deliverable_complete")) is not bool or g.get("deliverable_complete") != w["deliverable_complete"]:
            errors.append(f"FAIL: milestones[{i}].deliverable_complete mismatch.")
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
