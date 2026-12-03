#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED_TYPES = {"postcard", "letter", "flyer", "catalog", "envelope", "booklet", "label", "brochure"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict) or set(data.keys()) != {"items"}:
        return ["FIX: Top-level object must have exactly the key `items`."]
    if not isinstance(data["items"], list):
        return ["FIX: `items` must be an array."]
    for i, it in enumerate(data["items"]):
        if not isinstance(it, dict) or set(it.keys()) != {"item_type", "size"}:
            fixes.append(f"FIX: items[{i}] must have exactly the keys item_type and size.")
            continue
        if not isinstance(it["item_type"], str) or it["item_type"] not in ALLOWED_TYPES:
            fixes.append(f"FIX: items[{i}].item_type must be one of the allowed item types.")
        if not isinstance(it["size"], str):
            fixes.append(f"FIX: items[{i}].size must be a string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = json.loads(output)
    if got != exp:
        errors.append("FAIL: items do not match expected answer.")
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
