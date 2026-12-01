#!/usr/bin/env python3
"""Deterministic checker for s0167: total duty owed on a shipment."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> dict | None:
    try:
        obj = json.loads(output.strip())
    except (json.JSONDecodeError, ValueError):
        return None
    return obj if isinstance(obj, dict) else None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output must be a single JSON object with no fences or prose."]
    if set(obj.keys()) != {"shipment_id", "duty_owed", "currency"}:
        fixes.append("FIX: Output must have exactly the keys shipment_id, duty_owed, currency.")
    if not isinstance(obj.get("shipment_id"), str):
        fixes.append("FIX: shipment_id must be a string.")
    if not (isinstance(obj.get("duty_owed"), (int, float)) and not isinstance(obj.get("duty_owed"), bool)):
        fixes.append("FIX: duty_owed must be a number.")
    if obj.get("currency") != "USD" or not isinstance(obj.get("currency"), str):
        fixes.append("FIX: currency must be the string \"USD\".")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if type(obj["shipment_id"]) is not str or obj["shipment_id"] != exp["shipment_id"]:
        errors.append("FAIL: shipment_id mismatch.")
    got = obj["duty_owed"]
    if type(got) not in (int, float):
        errors.append("FAIL: duty_owed wrong type.")
    elif not math.isclose(float(got), float(exp["duty_owed"]), rel_tol=0, abs_tol=0.005):
        errors.append("FAIL: duty_owed value mismatch.")
    if type(obj["currency"]) is not str or obj["currency"] != "USD":
        errors.append("FAIL: currency mismatch.")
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
