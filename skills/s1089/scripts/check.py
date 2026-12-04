#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CATEGORIES = {"billing", "delivery", "product_defect", "account_access", "other"}
VERIFIED = {"yes", "no", "partial"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; reply with the bare JSON object."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be one valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    keys = {"case_id", "customer_name", "problem_category", "change_verified", "changes_applied", "changes_required", "days_to_resolve", "follow_up_date"}
    if set(obj) != keys:
        fixes.append("FIX: Output must have exactly the eight required keys.")
    if obj.get("problem_category") not in CATEGORIES:
        fixes.append("FIX: problem_category must be one of the allowed categories.")
    if obj.get("change_verified") not in VERIFIED:
        fixes.append("FIX: change_verified must be yes, no, or partial.")
    for k in ("changes_applied", "changes_required", "days_to_resolve"):
        if not _is_int(obj.get(k)):
            fixes.append(f"FIX: {k} must be an integer.")
    if not isinstance(obj.get("follow_up_date"), str) or not DATE_RE.match(obj["follow_up_date"]):
        fixes.append("FIX: follow_up_date must be YYYY-MM-DD.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k, v in exp.items():
        got = obj.get(k)
        if type(got) is not type(v):
            errors.append(f"FAIL: {k} has wrong type.")
        elif isinstance(v, float):
            if abs(got - v) > 1e-9:
                errors.append(f"FAIL: {k} differs from expected.")
        elif got != v:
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
