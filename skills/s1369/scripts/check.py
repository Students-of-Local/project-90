#!/usr/bin/env python3
"""Deterministic two-layer checker for s1369."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

FIELDS = [
    "job_id", "process", "base_material", "part_length_mm",
    "tolerance_mm", "quantity", "due_date", "schedule_status",
]
PROCESSES = {"welding", "soldering", "brazing"}
STATUSES = {"on_schedule", "behind_schedule", "ahead_of_schedule"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output.strip())
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg})."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a single JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    missing = [f for f in FIELDS if f not in obj]
    extra = [k for k in obj if k not in FIELDS]
    if missing:
        fixes.append(f"FIX: Missing keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected keys: {', '.join(extra)}.")
    if isinstance(obj.get("process"), str) and obj["process"] not in PROCESSES:
        fixes.append("FIX: process must be welding, soldering, or brazing.")
    if isinstance(obj.get("schedule_status"), str) and obj["schedule_status"] not in STATUSES:
        fixes.append("FIX: schedule_status must be on_schedule, behind_schedule, or ahead_of_schedule.")
    if isinstance(obj.get("due_date"), str) and not DATE_RE.match(obj["due_date"]):
        fixes.append("FIX: due_date must be YYYY-MM-DD.")
    q = obj.get("quantity")
    if q is not None and (type(q) is not int):
        fixes.append("FIX: quantity must be an integer.")
    return fixes


def _same(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
            pass
        else:
            return False
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)):
        if isinstance(a, float) or isinstance(b, float):
            return abs(float(a) - float(b)) <= 1e-9 * max(1.0, abs(float(b)))
        return a == b
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for f in FIELDS:
        if not _same(obj[f], exp[f]):
            errors.append(f"FAIL: {f} expected {exp[f]!r} got {obj[f]!r}.")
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
