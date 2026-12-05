#!/usr/bin/env python3
"""Two-layer checker for s0412 maintenance schedule reports."""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path
from typing import Any

VALID_STATUS = {"due", "overdue", "scheduled"}


def _parse_output(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg}). Return one JSON object only."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse_output(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for key in ("site", "report_date", "entries"):
        if key not in obj:
            fixes.append(f"FIX: Missing key '{key}'.")
    if not isinstance(obj.get("entries"), list):
        fixes.append("FIX: 'entries' must be an array.")
        return fixes
    for i, e in enumerate(obj["entries"]):
        if not isinstance(e, dict):
            fixes.append(f"FIX: entries[{i}] must be an object.")
            continue
        if e.get("status") not in VALID_STATUS:
            fixes.append(f"FIX: entries[{i}].status must be one of due, overdue, scheduled.")
        try:
            _dt.date.fromisoformat(str(e.get("next_due")))
        except ValueError:
            fixes.append(f"FIX: entries[{i}].next_due must be a YYYY-MM-DD date.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj) is not dict:
        return ["FAIL: output is not an object"]
    if set(obj.keys()) != {"site", "report_date", "entries"}:
        return ["FAIL: top-level keys differ"]
    if obj["site"] != exp["site"]:
        errors.append("FAIL: site differs")
    if obj["report_date"] != exp["report_date"]:
        errors.append("FAIL: report_date differs")
    exp_entries = exp["entries"]
    if type(obj["entries"]) is not list or len(obj["entries"]) != len(exp_entries):
        return errors + ["FAIL: entries count differs"]
    for i, (got, want) in enumerate(zip(obj["entries"], exp_entries)):
        if type(got) is not dict or set(got.keys()) != {"unit_id", "next_due", "status"}:
            errors.append(f"FAIL: entries[{i}] keys differ")
            continue
        if got["unit_id"] != want["unit_id"]:
            errors.append(f"FAIL: entries[{i}].unit_id differs")
        if got["next_due"] != want["next_due"]:
            errors.append(f"FAIL: entries[{i}].next_due differs")
        if got["status"] != want["status"]:
            errors.append(f"FAIL: entries[{i}].status differs")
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
