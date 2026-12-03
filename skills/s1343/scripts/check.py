#!/usr/bin/env python3
"""Two-layer checker for s1343 (watch and clock repair records)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TYPES = {"wristwatch", "pocket watch", "wall clock", "mantel clock", "alarm clock"}
WORK = {"cleaning and oiling", "mainspring replacement", "crystal replacement", "battery replacement", "movement overhaul"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc}). Return one JSON object only."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict) or set(data) != {"shop_name", "repairs"}:
        fixes.append("FIX: Top-level object must have exactly the keys shop_name and repairs.")
        return fixes
    if not isinstance(data["repairs"], list):
        fixes.append("FIX: repairs must be an array.")
        return fixes
    for i, r in enumerate(data["repairs"]):
        if not isinstance(r, dict):
            fixes.append(f"FIX: repairs[{i}] must be an object.")
            continue
        if r.get("timepiece_type") not in TYPES:
            fixes.append(f"FIX: repairs[{i}].timepiece_type must be one of the listed enum values.")
        if r.get("work_performed") not in WORK:
            fixes.append(f"FIX: repairs[{i}].work_performed must be one of the listed enum values.")
        c = r.get("charge_dollars")
        if not isinstance(c, (int, float)) or isinstance(c, bool) or c < 0:
            fixes.append(f"FIX: repairs[{i}].charge_dollars must be a non-negative number with no $ or commas.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got, _ = _parse(output)
    if got.get("shop_name") != exp["shop_name"]:
        errors.append("FAIL: shop_name differs from expected.")
    if len(got["repairs"]) != len(exp["repairs"]):
        errors.append("FAIL: number of repairs differs from expected.")
        return errors
    for i, (g, e) in enumerate(zip(got["repairs"], exp["repairs"])):
        for key in ("timepiece_type", "model_number", "serial_number", "work_performed"):
            if type(g.get(key)) is not str or g.get(key) != e[key]:
                errors.append(f"FAIL: repairs[{i}].{key} differs from expected.")
        ge, ee = g.get("charge_dollars"), e["charge_dollars"]
        if type(ge) not in (int, float) or abs(float(ge) - float(ee)) > 0.005:
            errors.append(f"FAIL: repairs[{i}].charge_dollars differs from expected.")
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
