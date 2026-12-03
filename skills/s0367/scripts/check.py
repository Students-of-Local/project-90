#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["title", "host", "severity", "cvss_score", "status", "evidence", "remediation"]
SEVERITIES = {"critical", "high", "medium", "low", "informational"}
STATUSES = {"open", "remediated", "accepted"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys title, host, severity, cvss_score, status, evidence, remediation.")
    if obj.get("severity") not in SEVERITIES:
        fixes.append("FIX: severity must be critical, high, medium, low, or informational.")
    if obj.get("status") not in STATUSES:
        fixes.append("FIX: status must be open, remediated, or accepted.")
    if not isinstance(obj.get("cvss_score"), (int, float)) or isinstance(obj.get("cvss_score"), bool):
        fixes.append("FIX: cvss_score must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp.get(k), obj.get(k)
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} has wrong type.")
        elif isinstance(ev, float):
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
