#!/usr/bin/env python3
"""Deterministic two-layer checker for s1256.

Layer 1 (check_runtime): sees only the input and the candidate output.
Layer 2 (check_grade): adds comparison against the hidden expected answer.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except Exception:
        return None


def _is_date(s: Any) -> bool:
    if not isinstance(s, str):
        return False
    try:
        _dt.date.fromisoformat(s)
        return len(s) == 10
    except ValueError:
        return False


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object with no fences or prose."]
    for key in ("office", "as_of_date", "items", "overdue_count"):
        if key not in obj:
            fixes.append(f"FIX: Missing top-level key {key!r}.")
    items = obj.get("items")
    if isinstance(items, list):
        for i, it in enumerate(items):
            if not isinstance(it, dict):
                fixes.append(f"FIX: items[{i}] must be an object.")
                continue
            if not _is_date(it.get("follow_up_due")):
                fixes.append(f"FIX: items[{i}].follow_up_due must be YYYY-MM-DD.")
            if it.get("overdue") not in ("yes", "no"):
                fixes.append(f"FIX: items[{i}].overdue must be \"yes\" or \"no\".")
            if it.get("status") not in ("awaiting_reply", "reply_sent", "escalated"):
                fixes.append(f"FIX: items[{i}].status must be one of the allowed values.")
    return fixes


def _same_number(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if type(a) is not type(b):
        return False
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if obj.get("office") != exp["office"]:
        errors.append("FAIL: office differs.")
    if obj.get("as_of_date") != exp["as_of_date"]:
        errors.append("FAIL: as_of_date differs.")
    if not _same_number(obj.get("overdue_count"), exp["overdue_count"]):
        errors.append("FAIL: overdue_count differs.")
    got_items = obj.get("items", [])
    exp_items = exp["items"]
    if len(got_items) != len(exp_items):
        errors.append("FAIL: item count differs.")
        return errors
    for i, (g, e) in enumerate(zip(got_items, exp_items)):
        for field in ("ref", "owner", "follow_up_due", "status", "overdue"):
            if g.get(field) != e[field]:
                errors.append(f"FAIL: items[{i}].{field} differs.")
        if not _same_number(g.get("days_outstanding"), e["days_outstanding"]):
            errors.append(f"FAIL: items[{i}].days_outstanding differs.")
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
