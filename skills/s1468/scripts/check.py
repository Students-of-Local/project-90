#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

STATUSES = {"driving", "on_duty", "off_duty", "completed", "pending"}
KINDS = {"hours", "service"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _num_ok(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) < 0.005


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    try:
        obj = json.loads(output)
    except Exception:
        return ["FIX: Output must be a single JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in ("driver", "vehicle", "log_kind", "entries", "total_hours"):
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    if obj.get("log_kind") not in KINDS:
        fixes.append("FIX: log_kind must be hours or service.")
    for i, e in enumerate(obj.get("entries", []) if isinstance(obj.get("entries"), list) else []):
        if not isinstance(e, dict):
            fixes.append(f"FIX: entries[{i}] must be an object.")
            continue
        if not isinstance(e.get("date"), str) or not DATE_RE.match(e.get("date", "")):
            fixes.append(f"FIX: entries[{i}].date must be YYYY-MM-DD.")
        if e.get("status") not in STATUSES:
            fixes.append(f"FIX: entries[{i}].status is not an allowed value.")
        if isinstance(e.get("hours"), bool) or not isinstance(e.get("hours"), (int, float)):
            fixes.append(f"FIX: entries[{i}].hours must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output)
    if obj.get("driver") != exp["driver"]:
        errors.append("FAIL: driver differs.")
    if obj.get("vehicle") != exp["vehicle"]:
        errors.append("FAIL: vehicle differs.")
    if obj.get("log_kind") != exp["log_kind"]:
        errors.append("FAIL: log_kind differs.")
    if len(obj.get("entries", [])) != len(exp["entries"]):
        errors.append("FAIL: entry count differs.")
    else:
        for i, (g, e) in enumerate(zip(obj["entries"], exp["entries"])):
            if g.get("date") != e["date"] or g.get("label") != e["label"] or g.get("status") != e["status"]:
                errors.append(f"FAIL: entries[{i}] text differs.")
            if not _num_ok(g.get("hours"), e["hours"]):
                errors.append(f"FAIL: entries[{i}].hours differs.")
    if not _num_ok(obj.get("total_hours"), exp["total_hours"]):
        errors.append("FAIL: total_hours differs.")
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
