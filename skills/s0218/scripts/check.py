#!/usr/bin/env python3
"""Two-layer checker for s0218."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VALID_STATUS = {"on_time", "late", "pending"}


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be a single JSON object."]
    if set(data.keys()) != {"project", "milestones"}:
        fixes.append("FIX: Top-level keys must be exactly project and milestones.")
    if not isinstance(data.get("project"), str):
        fixes.append("FIX: project must be a string.")
    ms = data.get("milestones")
    if not isinstance(ms, list):
        fixes.append("FIX: milestones must be an array.")
        return fixes
    for i, m in enumerate(ms):
        if not isinstance(m, dict) or set(m.keys()) != {"name", "status", "delivered_count"}:
            fixes.append(f"FIX: milestone {i} must have exactly name, status, delivered_count.")
            continue
        if m["status"] not in VALID_STATUS:
            fixes.append(f"FIX: milestone {i} status must be on_time, late, or pending.")
        dc = m["delivered_count"]
        if type(dc) is not int or dc < 0:
            fixes.append(f"FIX: milestone {i} delivered_count must be a non-negative integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = _parse(output)
    exp = case["expected"]
    if type(data["project"]) is not str or data["project"] != exp["project"]:
        errors.append("FAIL: project mismatch.")
    if len(data["milestones"]) != len(exp["milestones"]):
        errors.append("FAIL: milestone count mismatch.")
        return errors
    for i, (got, want) in enumerate(zip(data["milestones"], exp["milestones"])):
        if type(got["name"]) is not str or got["name"] != want["name"]:
            errors.append(f"FAIL: milestone {i} name mismatch.")
        if got["status"] != want["status"]:
            errors.append(f"FAIL: milestone {i} status mismatch.")
        if type(got["delivered_count"]) is not int or got["delivered_count"] != want["delivered_count"]:
            errors.append(f"FAIL: milestone {i} delivered_count mismatch.")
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
