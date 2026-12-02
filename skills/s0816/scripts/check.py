#!/usr/bin/env python3
"""Two-layer checker for s0816."""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["patient_id", "encounter_date", "visit_type", "gestational_weeks", "status", "next_visit_date"]
VISIT_TYPES = {"prenatal", "postpartum", "intrapartum", "well_woman"}
STATUSES = {"stable", "monitor", "refer"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output.strip())
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _is_date(s: Any) -> bool:
    if not isinstance(s, str):
        return False
    try:
        _dt.date.fromisoformat(s)
        return len(s) == 10
    except ValueError:
        return False


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Use exactly these keys: " + ", ".join(KEYS) + ".")
        return fixes
    if not isinstance(obj["patient_id"], str) or not obj["patient_id"]:
        fixes.append("FIX: patient_id must be a non-empty string.")
    if not _is_date(obj["encounter_date"]):
        fixes.append("FIX: encounter_date must be YYYY-MM-DD.")
    if obj["visit_type"] not in VISIT_TYPES:
        fixes.append("FIX: visit_type must be one of prenatal, postpartum, intrapartum, well_woman.")
    gw = obj["gestational_weeks"]
    if type(gw) is not int or not (0 <= gw <= 45):
        fixes.append("FIX: gestational_weeks must be an integer from 0 to 45.")
    if obj["status"] not in STATUSES:
        fixes.append("FIX: status must be one of stable, monitor, refer.")
    if not _is_date(obj["next_visit_date"]):
        fixes.append("FIX: next_visit_date must be YYYY-MM-DD.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        e, g = exp[k], obj[k]
        if type(e) is not type(g):
            errors.append(f"FAIL: {k} has wrong JSON type.")
        elif isinstance(e, float):
            if abs(e - g) > 1e-9:
                errors.append(f"FAIL: {k} differs.")
        elif e != g:
            errors.append(f"FAIL: {k} differs.")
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
