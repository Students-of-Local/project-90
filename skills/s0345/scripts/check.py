#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"success", "partial", "failed"}
KEYS = ["source", "destination", "status", "last_run"]


def _parse(output: str):
    try:
        return json.loads(output), []
    except Exception:
        return None, ["FIX: Output is not valid JSON."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    if not isinstance(obj, dict) or sorted(obj.keys()) != sorted(KEYS):
        return ["FIX: Output must be an object with exactly the keys source, destination, status, last_run."]
    if obj["status"] not in STATUSES:
        return ["FIX: status must be success, partial or failed."]
    lr = obj["last_run"]
    if not (isinstance(lr, str) and len(lr) == 20 and lr.endswith("Z") and lr[10] == "T"):
        return ["FIX: last_run must be YYYY-MM-DDTHH:MM:SSZ."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]) or obj[k] != exp[k]:
            errors.append(f"FAIL: {k} mismatch.")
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
