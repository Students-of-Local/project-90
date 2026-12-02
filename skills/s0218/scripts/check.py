#!/usr/bin/env python3
"""Two-layer checker for s0218."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"on_time", "late", "early"}


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return None


def _is_int(v: Any) -> bool:
    return type(v) is int


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be one JSON object."]
    if set(data.keys()) != {"project", "milestones"}:
        fixes.append("FIX: Output must have exactly the keys project and milestones.")
    if not isinstance(data.get("project"), str):
        fixes.append("FIX: project must be a string.")
    ms = data.get("milestones")
    if not isinstance(ms, list):
        fixes.append("FIX: milestones must be an array.")
        return fixes
    for i, m in enumerate(ms):
        if not isinstance(m, dict) or set(m.keys()) != {"milestone", "status", "days_variance", "deliverables_complete", "deliverables_total"}:
            fixes.append(f"FIX: milestone {i} must have exactly the five required keys.")
            continue
        if m["status"] not in STATUSES:
            fixes.append(f"FIX: milestone {i} status must be on_time, late, or early.")
        if not _is_int(m["days_variance"]):
            fixes.append(f"FIX: milestone {i} days_variance must be an integer.")
        else:
            v = m["days_variance"]
            want = "late" if v > 0 else ("early" if v < 0 else "on_time")
            if m["status"] in STATUSES and m["status"] != want:
                fixes.append(f"FIX: milestone {i} status must match days_variance sign.")
        for k in ("deliverables_complete", "deliverables_total"):
            if not _is_int(m[k]):
                fixes.append(f"FIX: milestone {i} {k} must be an integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = json.loads(output)
    if got != exp:
        errors.append("FAIL: output does not match expected answer.")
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
