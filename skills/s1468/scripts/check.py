#!/usr/bin/env python3
"""Two-layer checker for s1468."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["driver", "vehicle", "period", "total_hours", "hours_status", "service_status", "last_service_date"]
TEXT = ["driver", "vehicle", "period", "last_service_date", "hours_status", "service_status"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output.strip())
    except Exception:
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes = []
    for k in REQUIRED:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    extra = set(obj) - set(REQUIRED)
    if extra:
        fixes.append(f"FIX: Remove extra keys {sorted(extra)}.")
    if obj.get("hours_status") not in ("within", "exceeds"):
        fixes.append("FIX: hours_status must be within or exceeds.")
    if obj.get("service_status") not in ("current", "due", "overdue"):
        fixes.append("FIX: service_status must be current, due or overdue.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in REQUIRED:
        ev, gv = exp[k], obj[k]
        if k == "total_hours":
            if isinstance(gv, bool) or not isinstance(gv, (int, float)):
                errors.append("FAIL: total_hours must be a number.")
            elif abs(float(gv) - float(ev)) >= 0.05:
                errors.append("FAIL: total_hours differs.")
        elif type(gv) is not type(ev) or gv != ev:
            errors.append(f"FAIL: {k} differs (expected {ev!r}, got {gv!r}).")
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
