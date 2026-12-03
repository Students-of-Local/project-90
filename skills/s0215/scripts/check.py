#!/usr/bin/env python3
"""Two-layer checker for s0215: collect license fees."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"collected", "pending", "waived"}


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
    fixes: list[str] = []
    if set(obj.keys()) != {"total_collected", "lines"}:
        fixes.append("FIX: Output must have exactly the keys total_collected and lines.")
    if not isinstance(obj.get("lines"), list):
        fixes.append("FIX: lines must be an array.")
        return fixes
    for ln in obj["lines"]:
        if not isinstance(ln, dict):
            fixes.append("FIX: Each line must be an object.")
            continue
        if ln.get("payment_status") not in STATUSES:
            fixes.append("FIX: payment_status must be collected, pending or waived.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj["total_collected"]) is not type(exp["total_collected"]):
        errors.append("FAIL: total_collected has wrong JSON type.")
    elif abs(float(obj["total_collected"]) - float(exp["total_collected"])) > 1e-6:
        errors.append("FAIL: total_collected differs from expected.")
    if obj["lines"] != exp["lines"]:
        errors.append("FAIL: lines differ from expected.")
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
