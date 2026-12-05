#!/usr/bin/env python3
"""Two-layer checker for s0571."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["client_name", "report_date", "presenting_concern", "assessment_score", "risk_level", "session_count", "paperwork"]
RISK = {"low", "moderate", "high"}
STATUS = {"complete", "pending", "missing"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception:
        return None, ["FIX: Output is not valid JSON."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    fixes = []
    for k in REQUIRED:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    if isinstance(obj.get("assessment_score"), bool) or not isinstance(obj.get("assessment_score"), int):
        fixes.append("FIX: assessment_score must be an integer.")
    if isinstance(obj.get("session_count"), bool) or not isinstance(obj.get("session_count"), int):
        fixes.append("FIX: session_count must be an integer.")
    if obj.get("risk_level") not in RISK:
        fixes.append("FIX: risk_level must be low, moderate, or high.")
    if not isinstance(obj.get("paperwork"), list):
        fixes.append("FIX: paperwork must be an array.")
    else:
        for item in obj["paperwork"]:
            if not isinstance(item, dict) or item.get("status") not in STATUS:
                fixes.append("FIX: each paperwork status must be complete, pending, or missing.")
                break
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in REQUIRED:
        if obj.get(k) != exp.get(k):
            errors.append(f"FAIL: {k} differs from expected.")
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
