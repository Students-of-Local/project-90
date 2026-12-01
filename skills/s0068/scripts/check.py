#!/usr/bin/env python3
"""Two-layer checker for s0068.

Layer 1 (check_runtime): sees only the input and the output.
Layer 2 (check_grade): adds comparison against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = ["reviewed", "summary"]
SUMMARY_KEYS = ["total", "adherent", "non_adherent"]
ITEM_KEYS = ["record_id", "type", "adherent", "reason"]


def _parse(output: str) -> tuple[Any, list[str]]:
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty."]
    try:
        return json.loads(text), []
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object with no fences or extra prose."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, errs = _parse(output)
    if errs:
        return errs
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    for k in TOP_KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing top-level key '{k}'.")
    if fixes:
        return fixes
    reviewed = obj["reviewed"]
    summary = obj["summary"]
    if not isinstance(reviewed, list):
        fixes.append("FIX: 'reviewed' must be an array.")
        return fixes
    for i, item in enumerate(reviewed):
        if not isinstance(item, dict):
            fixes.append(f"FIX: reviewed[{i}] must be an object.")
            continue
        for k in ITEM_KEYS:
            if k not in item:
                fixes.append(f"FIX: reviewed[{i}] missing '{k}'.")
        if "adherent" in item and not isinstance(item["adherent"], bool):
            fixes.append(f"FIX: reviewed[{i}].adherent must be a JSON boolean true or false.")
        if "reason" in item and not isinstance(item["reason"], str):
            fixes.append(f"FIX: reviewed[{i}].reason must be a string.")
    if not isinstance(summary, dict):
        fixes.append("FIX: 'summary' must be an object.")
        return fixes
    for k in SUMMARY_KEYS:
        if k not in summary:
            fixes.append(f"FIX: summary missing '{k}'.")
        elif not isinstance(summary[k], int) or isinstance(summary[k], bool):
            fixes.append(f"FIX: summary.{k} must be an integer.")
    if fixes:
        return fixes
    yes = sum(1 for it in reviewed if isinstance(it, dict) and it.get("adherent") is True)
    no = sum(1 for it in reviewed if isinstance(it, dict) and it.get("adherent") is False)
    if summary["total"] != len(reviewed):
        fixes.append("FIX: summary.total must equal the number of items in reviewed.")
    if summary["adherent"] != yes:
        fixes.append("FIX: summary.adherent must equal the count of adherent true items.")
    if summary["non_adherent"] != no:
        fixes.append("FIX: summary.non_adherent must equal the count of adherent false items.")
    return fixes


def _same(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, float):
        return abs(a - b) < 1e-9
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    expected = case["expected"]
    if not _same(obj, expected):
        for k in TOP_KEYS:
            if not _same(obj.get(k), expected.get(k)):
                errors.append(f"FAIL: field '{k}' differs from expected.")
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
