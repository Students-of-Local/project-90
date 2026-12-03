#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ENTRY_KEYS = ["account_holder", "account_type", "account_number", "opened_on", "branch"]
TYPES = {"checking", "savings", "money_market"}
KINDS = {"form", "document"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception as exc:
        return None, [f"FIX: Output is not valid JSON ({exc})."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    if not isinstance(obj, dict) or set(obj) != {"entry_record", "files"}:
        return ["FIX: Top-level must be an object with exactly entry_record and files."]
    rec = obj["entry_record"]
    if not isinstance(rec, dict) or set(rec) != set(ENTRY_KEYS):
        fixes.append("FIX: entry_record must have exactly the five required keys.")
    elif rec["account_type"] not in TYPES:
        fixes.append("FIX: account_type must be checking, savings, or money_market.")
    if not isinstance(obj["files"], list):
        fixes.append("FIX: files must be an array.")
    else:
        for item in obj["files"]:
            if not isinstance(item, dict) or set(item) != {"name", "kind"} or item["kind"] not in KINDS:
                fixes.append("FIX: each file needs name and kind of form or document.")
                break
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in ENTRY_KEYS:
        if type(obj["entry_record"][k]) is not str or obj["entry_record"][k] != exp["entry_record"][k]:
            errors.append(f"FAIL: entry_record.{k} mismatch.")
    if obj["files"] != exp["files"]:
        errors.append("FAIL: files mismatch.")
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
