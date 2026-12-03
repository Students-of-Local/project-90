#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["facility", "party", "date", "start_time", "end_time", "status"]
STATUSES = {"booked", "conflict"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output.strip())
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg})."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be one JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys facility, party, date, start_time, end_time, status.")
    if obj.get("status") not in STATUSES:
        fixes.append("FIX: status must be \"booked\" or \"conflict\".")
    for k in ("start_time", "end_time"):
        v = obj.get(k)
        if not isinstance(v, str) or len(v) != 5 or v[2] != ":":
            fixes.append(f"FIX: {k} must be HH:MM (24-hour).")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj, _ = _parse(output)
    for k in KEYS:
        ev = exp[k]
        gv = obj[k]
        if type(gv) is not type(ev):
            errors.append(f"FAIL: {k} has wrong JSON type.")
        elif gv != ev:
            errors.append(f"FAIL: {k} expected {ev!r}, got {gv!r}.")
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
