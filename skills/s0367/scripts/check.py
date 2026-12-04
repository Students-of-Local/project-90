#!/usr/bin/env python3
"""Two-layer checker for s0367 (penetration test findings)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SEVERITIES = {"critical", "high", "medium", "low", "informational"}
STATUSES = {"open", "remediated", "accepted_risk", "false_positive"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str):
    try:
        return json.loads(output), None
    except json.JSONDecodeError as exc:
        return None, f"FIX: Output is not valid JSON ({exc.msg})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    if output.lstrip().startswith("`"):
        fixes.append("FIX: Remove markdown fences; output raw JSON only.")
    obj, err = _parse(output)
    if err:
        return fixes + [err]
    if not isinstance(obj, dict):
        return fixes + ["FIX: Top-level value must be a JSON object."]
    want = ["client", "test_window_end", "tester_count", "findings", "open_count", "critical_or_high_count"]
    if set(obj.keys()) != set(want):
        fixes.append(f"FIX: Top-level keys must be exactly {want}.")
    if not isinstance(obj.get("client"), str):
        fixes.append("FIX: client must be a string.")
    if not isinstance(obj.get("test_window_end"), str) or not DATE_RE.match(obj["test_window_end"]):
        fixes.append("FIX: test_window_end must be YYYY-MM-DD.")
    if type(obj.get("tester_count")) is not int:
        fixes.append("FIX: tester_count must be an integer.")
    findings = obj.get("findings")
    if not isinstance(findings, list):
        fixes.append("FIX: findings must be an array.")
        return fixes
    for i, f in enumerate(findings):
        if not isinstance(f, dict):
            fixes.append(f"FIX: findings[{i}] must be an object.")
            continue
        if f.get("severity") not in SEVERITIES:
            fixes.append(f"FIX: findings[{i}].severity must be one of {sorted(SEVERITIES)}.")
        if f.get("status") not in STATUSES:
            fixes.append(f"FIX: findings[{i}].status must be one of {sorted(STATUSES)}.")
        if type(f.get("repro_steps_count")) is not int:
            fixes.append(f"FIX: findings[{i}].repro_steps_count must be an integer.")
        if isinstance(f.get("cvss_score"), bool) or not isinstance(f.get("cvss_score"), (int, float)):
            fixes.append(f"FIX: findings[{i}].cvss_score must be a number.")
        if f.get("retested") not in ("yes", "no"):
            fixes.append(f"FIX: findings[{i}].retested must be \"yes\" or \"no\".")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if json.dumps(obj, sort_keys=True) != json.dumps(exp, sort_keys=True):
        if obj.get("client") != exp.get("client"):
            errors.append("FAIL: client differs.")
        if obj.get("test_window_end") != exp.get("test_window_end"):
            errors.append("FAIL: test_window_end differs.")
        if obj.get("tester_count") != exp.get("tester_count"):
            errors.append("FAIL: tester_count differs.")
        if obj.get("open_count") != exp.get("open_count"):
            errors.append("FAIL: open_count differs.")
        if obj.get("critical_or_high_count") != exp.get("critical_or_high_count"):
            errors.append("FAIL: critical_or_high_count differs.")
        if obj.get("findings") != exp.get("findings"):
            errors.append("FAIL: findings differ.")
        if not errors:
            errors.append("FAIL: output differs from expected.")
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
