#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VALID_STATUS = {"accepted", "waitlisted", "rejected"}
VALID_NOTIFY = {"email", "phone", "mail"}
VALID_NOTICE = {"Enrollment confirmed.", "Added to waitlist.", "Not eligible for this program."}
KEYS = ["applicant", "program", "status", "notify_via", "notice"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown code fences and output only the JSON object."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    extra = set(obj) - set(KEYS)
    if extra:
        fixes.append(f"FIX: Remove unexpected keys: {sorted(extra)}.")
    if fixes:
        return fixes
    for k in ("applicant", "program"):
        if not isinstance(obj[k], str):
            fixes.append(f"FIX: '{k}' must be a string.")
    if obj["status"] not in VALID_STATUS:
        fixes.append("FIX: 'status' must be accepted, waitlisted, or rejected.")
    if obj["notify_via"] not in VALID_NOTIFY:
        fixes.append("FIX: 'notify_via' must be email, phone, or mail.")
    if obj["notice"] not in VALID_NOTICE:
        fixes.append("FIX: 'notice' must be one of the three allowed notices.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]) or obj[k] != exp[k]:
            errors.append(f"FAIL: '{k}' expected {exp[k]!r}, got {obj[k]!r}.")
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
