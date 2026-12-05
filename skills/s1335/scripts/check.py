#!/usr/bin/env python3
"""Deterministic two-layer checker for skill s1335."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({e})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict) or set(data.keys()) != {"records"}:
        return ["FIX: Top-level must be an object with exactly the key `records`."]
    if not isinstance(data["records"], list):
        return ["FIX: `records` must be an array."]
    for i, rec in enumerate(data["records"]):
        if not isinstance(rec, dict):
            fixes.append(f"FIX: records[{i}] must be an object.")
            continue
        for key in ("opened_on",):
            v = rec.get(key)
            if not isinstance(v, str) or not DATE_RE.match(v):
                fixes.append(f"FIX: records[{i}].{key} must be YYYY-MM-DD.")
        if rec.get("status") not in ("open", "in_progress", "closed"):
            fixes.append(f"FIX: records[{i}].status must be open, in_progress or closed.")
        for j, rep in enumerate(rec.get("reports", []) or []):
            if not isinstance(rep, dict):
                fixes.append(f"FIX: records[{i}].reports[{j}] must be an object.")
                continue
            if rep.get("report_type") not in ("test", "maintenance"):
                fixes.append(f"FIX: records[{i}].reports[{j}].report_type must be test or maintenance.")
            if rep.get("result") not in ("pass", "fail", "not_applicable"):
                fixes.append(f"FIX: records[{i}].reports[{j}].result must be pass, fail or not_applicable.")
            d = rep.get("report_date")
            if not isinstance(d, str) or not DATE_RE.match(d):
                fixes.append(f"FIX: records[{i}].reports[{j}].report_date must be YYYY-MM-DD.")
    return fixes


def _same_value(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, float) or isinstance(b, float):
        return abs(float(a) - float(b)) < 1e-9
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_same_value(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_same_value(x, y) for x, y in zip(a, b))
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    expected = case["expected"]
    if not _same_value(data, expected):
        errors.append("FAIL: output does not match the expected records.")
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
