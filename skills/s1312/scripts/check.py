#!/usr/bin/env python3
"""Two-layer checker for s1312: medical equipment maintenance record."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
KEYS = ["device_id", "maintenance_count", "repair_count", "update_count",
        "total_repair_cost", "latest_service_date", "open_updates"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output.strip())
    except Exception:
        return None, ["FIX: Output is not valid JSON. Return one JSON object only, no fences."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    fixes = []
    extra = set(obj) - set(KEYS)
    missing = set(KEYS) - set(obj)
    if extra:
        fixes.append(f"FIX: Remove unexpected keys: {sorted(extra)}.")
    if missing:
        fixes.append(f"FIX: Add missing keys: {sorted(missing)}.")
    return obj, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for k in ("maintenance_count", "repair_count", "update_count"):
        v = obj.get(k)
        if type(v) is not int:
            fixes.append(f"FIX: {k} must be an integer.")
    v = obj.get("total_repair_cost")
    if type(v) not in (int, float):
        fixes.append("FIX: total_repair_cost must be a plain number.")
    d = obj.get("latest_service_date")
    if not isinstance(d, str) or not DATE_RE.match(d):
        fixes.append("FIX: latest_service_date must be YYYY-MM-DD.")
    if not isinstance(obj.get("open_updates"), list):
        fixes.append("FIX: open_updates must be an array of strings.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output.strip())
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if ev != ov or type(ev) is not type(ov):
                errors.append(f"FAIL: {k} mismatch.")
        elif isinstance(ev, (int, float)):
            if type(ov) not in (int, float):
                errors.append(f"FAIL: {k} must be numeric.")
            elif k == "total_repair_cost":
                if abs(float(ov) - float(ev)) > 0.005:
                    errors.append(f"FAIL: {k} expected {ev}, got {ov}.")
            elif type(ov) is not int or ov != ev:
                errors.append(f"FAIL: {k} expected {ev}, got {ov}.")
        elif ev != ov:
            errors.append(f"FAIL: {k} expected {ev!r}, got {ov!r}.")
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
