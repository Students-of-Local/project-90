#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

METHODS = {"courier", "mail", "hand_delivery", "electronic_transfer"}
COMPLETE = {"yes", "no"}
KEYS = ["printer", "method", "dispatch_date", "complete"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        data = json.loads(output)
    except (json.JSONDecodeError, ValueError):
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be a JSON object."]
    return data, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, errs = _parse(output)
    if errs:
        return errs
    fixes = []
    for k in KEYS:
        if k not in data:
            fixes.append(f"FIX: Missing key {k}.")
    extra = set(data) - set(KEYS)
    if extra:
        fixes.append(f"FIX: Remove extra keys {sorted(extra)}.")
    if data.get("method") not in METHODS:
        fixes.append("FIX: method must be one of courier, mail, hand_delivery, electronic_transfer.")
    if data.get("complete") not in COMPLETE:
        fixes.append("FIX: complete must be yes or no.")
    d = data.get("dispatch_date")
    if not (isinstance(d, str) and len(d) == 10 and d[4] == "-" and d[7] == "-"):
        fixes.append("FIX: dispatch_date must be YYYY-MM-DD.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        ev, gv = exp[k], data[k]
        if type(ev) is not type(gv) or ev != gv:
            errors.append(f"FAIL: {k} expected {ev!r} got {gv!r}.")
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
