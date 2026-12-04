#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED_TOP = ["controller", "backups", "total_bytes", "complete_count"]
REQUIRED_ITEM = ["item_name", "item_kind", "backup_file", "source_version", "size_bytes", "status"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:
        return None, f"FIX: Output is not valid JSON ({e}). Return one JSON object only, no fences."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    for k in REQUIRED_TOP:
        if k not in obj:
            fixes.append(f"FIX: Missing top-level key `{k}`.")
    if fixes:
        return fixes
    if not isinstance(obj["backups"], list):
        return ["FIX: `backups` must be an array."]
    for i, b in enumerate(obj["backups"]):
        if not isinstance(b, dict):
            fixes.append(f"FIX: backups[{i}] must be an object.")
            continue
        for k in REQUIRED_ITEM:
            if k not in b:
                fixes.append(f"FIX: backups[{i}] missing `{k}`.")
        if isinstance(b.get("size_bytes"), bool) or not isinstance(b.get("size_bytes"), int):
            fixes.append(f"FIX: backups[{i}].size_bytes must be an integer with no separators.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj.get("controller") != exp["controller"] or type(obj.get("controller")) is not str:
        errors.append("FAIL: controller differs from expected.")
    if type(obj.get("total_bytes")) is not int or obj["total_bytes"] != exp["total_bytes"]:
        errors.append("FAIL: total_bytes differs from expected.")
    if type(obj.get("complete_count")) is not int or obj["complete_count"] != exp["complete_count"]:
        errors.append("FAIL: complete_count differs from expected.")
    if obj.get("backups") != exp["backups"]:
        errors.append("FAIL: backups differ from expected.")
    if set(obj.keys()) != set(REQUIRED_TOP):
        errors.append("FAIL: unexpected top-level keys.")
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
