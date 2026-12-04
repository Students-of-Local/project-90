#!/usr/bin/env python3
"""Two-layer checker for s0818 (veterinary practice administration)."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TOL = 0.005


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg}). Return one JSON object only."]


def _num_ok(actual: Any, expected: Any) -> bool:
    if type(actual) is bool or not isinstance(actual, (int, float)):
        return False
    return math.isfinite(actual) and abs(actual - expected) <= TOL


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    data, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    keys = {"clinic", "appointments", "payments_total", "payments", "budget_remaining", "record_count"}
    if set(data) != keys:
        fixes.append(f"FIX: Top-level keys must be exactly {sorted(keys)}.")
    for a in data.get("appointments", []) if isinstance(data.get("appointments"), list) else []:
        if isinstance(a, dict) and not DATE_RE.match(str(a.get("date", ""))):
            fixes.append("FIX: Appointment dates must be YYYY-MM-DD.")
            break
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    exp = case["expected"]
    if not isinstance(data.get("clinic"), str) or data["clinic"] != exp["clinic"]:
        errors.append("FAIL: clinic does not match.")
    if data.get("appointments") != exp["appointments"]:
        errors.append("FAIL: appointments do not match.")
    if not _num_ok(data.get("payments_total"), exp["payments_total"]):
        errors.append("FAIL: payments_total does not match.")
    if data.get("payments") != exp["payments"]:
        errors.append("FAIL: payments do not match.")
    if not _num_ok(data.get("budget_remaining"), exp["budget_remaining"]):
        errors.append("FAIL: budget_remaining does not match.")
    rc = data.get("record_count")
    if type(rc) is not int or rc != exp["record_count"]:
        errors.append("FAIL: record_count does not match.")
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
