#!/usr/bin/env python3
"""Two-layer checker for s1335."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["work_order_id", "client", "report_type", "result", "interval_days"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes = []
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    if set(obj) - set(KEYS):
        fixes.append("FIX: Remove keys not in the schema.")
    if "interval_days" in obj and not (isinstance(obj["interval_days"], int) and not isinstance(obj["interval_days"], bool)):
        fixes.append("FIX: interval_days must be an integer.")
    if obj.get("report_type") not in ("test", "maintenance"):
        fixes.append("FIX: report_type must be test or maintenance.")
    if obj.get("result") not in ("pass", "fail"):
        fixes.append("FIX: result must be pass or fail.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if ev != ov or type(ev) is not type(ov):
                errors.append(f"FAIL: {k} mismatch.")
        elif isinstance(ev, int):
            if not (isinstance(ov, int) and not isinstance(ov, bool) and ov == ev):
                errors.append(f"FAIL: {k} mismatch.")
        else:
            if ov != ev:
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
