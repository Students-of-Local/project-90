#!/usr/bin/env python3
"""Deterministic two-layer checker for skill s1134."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = {"project_name", "items", "total_awaiting_visual_check"}
ITEM_KEYS = {"item_name", "open_modifications", "awaiting_visual_check"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    if set(data.keys()) != REQUIRED_KEYS:
        fixes.append("FIX: Output must have exactly the keys project_name, items, total_awaiting_visual_check.")
    items = data.get("items")
    if not isinstance(items, list):
        fixes.append("FIX: items must be an array.")
        return fixes
    yes = 0
    for i, it in enumerate(items):
        if not isinstance(it, dict) or set(it.keys()) != ITEM_KEYS:
            fixes.append(f"FIX: items[{i}] must have exactly item_name, open_modifications, awaiting_visual_check.")
            continue
        if type(it["open_modifications"]) is not int or it["open_modifications"] < 0:
            fixes.append(f"FIX: items[{i}].open_modifications must be a non-negative integer.")
        if it["awaiting_visual_check"] not in ("yes", "no"):
            fixes.append(f"FIX: items[{i}].awaiting_visual_check must be yes or no.")
        if it["awaiting_visual_check"] == "yes":
            yes += 1
    if type(data.get("total_awaiting_visual_check")) is not int:
        fixes.append("FIX: total_awaiting_visual_check must be an integer.")
    elif data["total_awaiting_visual_check"] != yes:
        fixes.append("FIX: total_awaiting_visual_check must equal the count of items marked yes.")
    return fixes


def _same_json(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_same_json(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_same_json(x, y) for x, y in zip(a, b))
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    exp = case["expected"]
    if not _same_json(data, exp):
        errors.append("FAIL: Output differs from expected answer.")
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
