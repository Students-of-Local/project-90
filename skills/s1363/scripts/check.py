#!/usr/bin/env python3
"""Checker for s1363: production data record."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KEYS = [
    "machine", "product_type", "product_name", "input_weight_kg",
    "output_weight_kg", "units_processed", "start_time", "end_time",
    "processing_minutes", "setpoint_temp_c",
]
TYPES = {
    "machine": str, "product_type": str, "product_name": str,
    "input_weight_kg": float, "output_weight_kg": float,
    "units_processed": int, "start_time": str, "end_time": str,
    "processing_minutes": int, "setpoint_temp_c": float,
}
TIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def _parse(output: str) -> dict[str, Any] | None:
    try:
        obj = json.loads(output.strip())
    except (json.JSONDecodeError, ValueError):
        return None
    return obj if isinstance(obj, dict) else None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output must be a single JSON object."]
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Keys must be exactly the required keys, in order.")
    for k in KEYS:
        if k not in obj:
            continue
        v = obj[k]
        if TYPES[k] is float:
            ok = isinstance(v, (int, float)) and not isinstance(v, bool)
        elif TYPES[k] is int:
            ok = isinstance(v, int) and not isinstance(v, bool)
        else:
            ok = isinstance(v, str)
        if not ok:
            fixes.append(f"FIX: {k} has the wrong JSON type.")
    for k in ("start_time", "end_time"):
        if isinstance(obj.get(k), str) and not TIME_RE.match(obj[k]):
            fixes.append(f"FIX: {k} must be YYYY-MM-DDTHH:MM:SSZ.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = _parse(output)
    for k in KEYS:
        if k not in exp:
            continue
        ev, gv = exp[k], obj[k]
        if TYPES[k] is float:
            if abs(float(gv) - float(ev)) > 1e-6:
                errors.append(f"FAIL: {k} expected {ev} got {gv}")
        elif gv != ev:
            errors.append(f"FAIL: {k} expected {ev!r} got {gv!r}")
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
