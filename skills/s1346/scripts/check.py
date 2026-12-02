#!/usr/bin/env python3
"""Two-layer checker for s1346."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["site_id", "latitude", "longitude", "status", "work_location", "distance_km"]
STATUSES = {"active", "decommissioned", "planned"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc}). Return only one JSON object."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append(f"FIX: Missing keys: {missing}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected keys: {extra}.")
    if obj.get("status") not in STATUSES:
        fixes.append("FIX: status must be active, decommissioned or planned.")
    for k in ("latitude", "longitude", "distance_km"):
        v = obj.get(k)
        if type(v) not in (int, float):
            fixes.append(f"FIX: {k} must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        ev = exp[k]
        ov = obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if ev is not ov:
                errors.append(f"FAIL: {k} mismatch.")
            continue
        if isinstance(ev, (int, float)):
            if type(ov) not in (int, float):
                errors.append(f"FAIL: {k} type mismatch.")
            elif abs(float(ov) - float(ev)) > 1e-6:
                errors.append(f"FAIL: {k} expected {ev}, got {ov}.")
            continue
        if type(ov) is not str or ov != ev:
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
