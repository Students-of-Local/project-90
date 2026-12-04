#!/usr/bin/env python3
"""Two-layer checker for s1211: production order item types and sizes."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> tuple[Any, list[str]]:
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty."]
    try:
        return json.loads(text), []
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single JSON object with no fences or prose."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != {"order_id", "items"}:
        return ["FIX: Output must have exactly the keys order_id and items."]
    if not isinstance(obj["order_id"], str):
        return ["FIX: order_id must be a string."]
    if not isinstance(obj["items"], list):
        return ["FIX: items must be an array."]
    for i, it in enumerate(obj["items"]):
        if not isinstance(it, dict) or set(it.keys()) != {"item_type", "item_size"}:
            fixes.append(f"FIX: items[{i}] must have exactly item_type and item_size.")
            continue
        if not isinstance(it["item_type"], str) or not isinstance(it["item_size"], str):
            fixes.append(f"FIX: items[{i}] values must be strings.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if obj["order_id"] != exp["order_id"]:
        errors.append("FAIL: order_id mismatch.")
    if len(obj["items"]) != len(exp["items"]):
        errors.append("FAIL: item count mismatch.")
        return errors
    for i, (got, want) in enumerate(zip(obj["items"], exp["items"])):
        if got["item_type"] != want["item_type"]:
            errors.append(f"FAIL: items[{i}].item_type mismatch.")
        if got["item_size"] != want["item_size"]:
            errors.append(f"FAIL: items[{i}].item_size mismatch.")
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
