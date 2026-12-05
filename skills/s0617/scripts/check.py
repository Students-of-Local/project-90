#!/usr/bin/env python3
"""Two-layer checker for s0617."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["library_name", "net_circulation", "materials_off_shelf", "equipment_out_of_service", "equipment_status"]
STATUSES = {"all_in_service", "some_out_of_service", "none_in_service"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output.strip())
    except json.JSONDecodeError:
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys library_name, net_circulation, materials_off_shelf, equipment_out_of_service, equipment_status.")
    for k in ("net_circulation", "materials_off_shelf", "equipment_out_of_service"):
        v = obj.get(k)
        if type(v) is not int:
            fixes.append(f"FIX: {k} must be an integer, not a string or float.")
    if obj.get("equipment_status") not in STATUSES:
        fixes.append("FIX: equipment_status must be one of all_in_service, some_out_of_service, none_in_service.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        ev, gv = exp[k], obj[k]
        if type(ev) is not type(gv):
            errors.append(f"FAIL: {k} type mismatch.")
        elif isinstance(ev, float):
            if abs(ev - gv) > 1e-9:
                errors.append(f"FAIL: {k} differs.")
        elif ev != gv:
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
