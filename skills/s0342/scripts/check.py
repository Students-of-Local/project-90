#!/usr/bin/env python3
"""Two-layer checker for s0342 install records."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CATEGORIES = {"network", "security", "firewall"}
STATUSES = {"installed", "failed", "pending"}


def _parse(output: str):
    try:
        return json.loads(output)
    except (ValueError, TypeError):
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    for key in ("host", "installs", "blocking_issues"):
        if key not in obj:
            fixes.append(f"FIX: Missing key {key}.")
    if not isinstance(obj.get("installs"), list):
        fixes.append("FIX: installs must be an array.")
    else:
        for i, item in enumerate(obj["installs"]):
            if not isinstance(item, dict):
                fixes.append(f"FIX: installs[{i}] must be an object.")
                continue
            if item.get("category") not in CATEGORIES:
                fixes.append(f"FIX: installs[{i}].category must be network, security, or firewall.")
            if item.get("status") not in STATUSES:
                fixes.append(f"FIX: installs[{i}].status must be installed, failed, or pending.")
    if not isinstance(obj.get("blocking_issues"), int) or isinstance(obj.get("blocking_issues"), bool):
        fixes.append("FIX: blocking_issues must be an integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if obj.get("host") != exp["host"]:
        errors.append("FAIL: host differs.")
    if obj.get("blocking_issues") != exp["blocking_issues"]:
        errors.append("FAIL: blocking_issues differs.")
    if obj.get("installs") != exp["installs"]:
        errors.append("FAIL: installs differs.")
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
