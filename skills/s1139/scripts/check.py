#!/usr/bin/env python3
"""Two-layer checker for s1139 publication master transmittal reports."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = ["publication", "printer", "delivery_method", "dispatch_date", "receipt_status", "file_count", "total_pages"]
METHODS = {"courier", "ftp", "email", "mail", "hand_delivery"}
STATUSES = {"received", "pending", "failed"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output is not valid JSON. Return one JSON object only, with no fences."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Use exactly the seven keys: " + ", ".join(KEYS) + ".")
        return fixes
    if obj["delivery_method"] not in METHODS:
        fixes.append("FIX: delivery_method must be one of courier, ftp, email, mail, hand_delivery.")
    if obj["receipt_status"] not in STATUSES:
        fixes.append("FIX: receipt_status must be one of received, pending, failed.")
    if not isinstance(obj["file_count"], int) or isinstance(obj["file_count"], bool):
        fixes.append("FIX: file_count must be an integer.")
    if not isinstance(obj["total_pages"], int) or isinstance(obj["total_pages"], bool):
        fixes.append("FIX: total_pages must be an integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        ev = exp[k]
        ov = obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if ev is not ov:
                errors.append(f"FAIL: {k} mismatch.")
            continue
        if isinstance(ev, int) and not isinstance(ev, bool):
            if not isinstance(ov, int) or isinstance(ov, bool) or ov != ev:
                errors.append(f"FAIL: {k} expected {ev!r}, got {ov!r}.")
            continue
        if isinstance(ev, float):
            if not isinstance(ov, (int, float)) or isinstance(ov, bool):
                errors.append(f"FAIL: {k} must be a number.")
            elif not math.isclose(float(ov), ev, rel_tol=0, abs_tol=1e-9):
                errors.append(f"FAIL: {k} expected {ev!r}, got {ov!r}.")
            continue
        if ev != ov:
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
