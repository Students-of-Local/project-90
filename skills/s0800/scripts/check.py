#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TEST_TYPES = {"EEG", "EMG/NCS", "EP", "polysomnography"}
STATUSES = {"normal", "abnormal", "inconclusive"}
KEYS = ["patient_id", "test_type", "summary_status", "abnormal_findings_count", "report_text"]


def _parse(output: str) -> dict[str, Any] | None:
    try:
        obj = json.loads(output.strip())
    except Exception:
        return None
    return obj if isinstance(obj, dict) else None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output must be a single JSON object."]
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must contain exactly the keys " + ", ".join(KEYS) + ".")
    if obj.get("test_type") not in TEST_TYPES:
        fixes.append("FIX: test_type must be one of EEG, EMG/NCS, EP, polysomnography.")
    if obj.get("summary_status") not in STATUSES:
        fixes.append("FIX: summary_status must be normal, abnormal, or inconclusive.")
    n = obj.get("abnormal_findings_count")
    if type(n) is not int or n < 0:
        fixes.append("FIX: abnormal_findings_count must be a non-negative integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = _parse(output)
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: {k} has wrong type.")
        elif obj[k] != exp[k]:
            errors.append(f"FAIL: {k} mismatch.")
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
