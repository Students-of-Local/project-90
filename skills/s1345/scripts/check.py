#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["project_id", "site", "percent_complete", "milestones_completed", "milestones_total", "status"]
STATUSES = {"on_track", "at_risk", "delayed", "complete"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    fixes = []
    for k in REQUIRED:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    for k in obj:
        if k not in REQUIRED:
            fixes.append(f"FIX: Unexpected key {k}.")
    return obj, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if not isinstance(obj.get("milestones_completed"), int) or isinstance(obj.get("milestones_completed"), bool):
        fixes.append("FIX: milestones_completed must be an integer.")
    if not isinstance(obj.get("milestones_total"), int) or isinstance(obj.get("milestones_total"), bool):
        fixes.append("FIX: milestones_total must be an integer.")
    if not isinstance(obj.get("percent_complete"), (int, float)) or isinstance(obj.get("percent_complete"), bool):
        fixes.append("FIX: percent_complete must be a number.")
    if obj.get("status") not in STATUSES:
        fixes.append("FIX: status must be one of on_track, at_risk, delayed, complete.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in REQUIRED:
        ev = exp[k]
        ov = obj[k]
        if isinstance(ev, bool) or type(ev) is not type(ov):
            errors.append(f"FAIL: {k} wrong type.")
            continue
        if isinstance(ev, float):
            if abs(ev - ov) > 1e-9:
                errors.append(f"FAIL: {k} differs.")
        elif ev != ov:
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
