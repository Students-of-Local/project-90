#!/usr/bin/env python3
"""Two-layer checker for s1335."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["work_order_id", "site", "equipment", "service_type", "test_result", "readings", "maintenance_items"]
SERVICE = {"installation", "repair", "maintenance", "test"}
RESULT = {"pass", "fail"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except json.JSONDecodeError as e:
        return None, f"FIX: Output is not valid JSON ({e.msg}). Output one JSON object only."


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Use exactly these keys in order: " + ", ".join(KEYS) + ".")
    for k in ["work_order_id", "site", "equipment"]:
        if not isinstance(obj.get(k), str):
            fixes.append(f"FIX: `{k}` must be a string.")
    if obj.get("service_type") not in SERVICE:
        fixes.append("FIX: `service_type` must be installation, repair, maintenance or test.")
    if obj.get("test_result") not in RESULT:
        fixes.append("FIX: `test_result` must be pass or fail.")
    readings = obj.get("readings")
    if not isinstance(readings, list):
        fixes.append("FIX: `readings` must be an array.")
    else:
        for r in readings:
            if not (isinstance(r, dict) and list(r.keys()) == ["parameter", "value", "unit"]
                    and isinstance(r["parameter"], str) and _is_num(r["value"]) and isinstance(r["unit"], str)):
                fixes.append("FIX: Each reading needs parameter (string), value (number), unit (string).")
                break
    items = obj.get("maintenance_items")
    if not (isinstance(items, list) and all(isinstance(i, str) for i in items)):
        fixes.append("FIX: `maintenance_items` must be an array of strings.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if k == "readings":
            if not isinstance(ov, list) or len(ov) != len(ev):
                errors.append("FAIL: readings length mismatch.")
                continue
            for a, b in zip(ev, ov):
                if a["parameter"] != b["parameter"] or a["unit"] != b["unit"]:
                    errors.append("FAIL: reading text mismatch.")
                if not _is_num(b["value"]) or abs(float(a["value"]) - float(b["value"])) > 1e-9:
                    errors.append("FAIL: reading value mismatch.")
        elif k == "maintenance_items":
            if ov != ev:
                errors.append("FAIL: maintenance_items mismatch.")
        elif type(ev) is not type(ov) or ev != ov:
            errors.append(f"FAIL: `{k}` mismatch.")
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
