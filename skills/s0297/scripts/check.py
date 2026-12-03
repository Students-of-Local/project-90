#!/usr/bin/env python3
"""Two-layer checker for the s0297 notice skill."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ["notice_type", "site", "feature", "status", "effective_date", "user_action", "message"]
NOTICE_TYPES = {"problem", "resolution", "change"}
STATUSES = {"investigating", "identified", "resolved", "scheduled", "deployed"}
ACTIONS = {"none", "re-login", "clear cache", "update bookmarks", "retry later"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str) -> dict[str, Any] | None:
    text = output.strip()
    try:
        obj = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return None
    return obj if isinstance(obj, dict) else None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output must be a single JSON object with no fences or prose."]
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must contain exactly the seven keys listed.")
    if obj.get("notice_type") not in NOTICE_TYPES:
        fixes.append("FIX: notice_type must be problem, resolution, or change.")
    if obj.get("status") not in STATUSES:
        fixes.append("FIX: status must be one of the five allowed values.")
    if obj.get("user_action") not in ACTIONS:
        fixes.append("FIX: user_action must be one of the five allowed values.")
    d = obj.get("effective_date")
    if not isinstance(d, str) or not DATE_RE.match(d):
        fixes.append("FIX: effective_date must be YYYY-MM-DD.")
    for k in ("site", "feature", "message"):
        if not isinstance(obj.get(k), str):
            fixes.append(f"FIX: {k} must be a string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} has wrong type.")
        elif ev != ov:
            errors.append(f"FAIL: {k} expected {ev!r}, got {ov!r}.")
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
