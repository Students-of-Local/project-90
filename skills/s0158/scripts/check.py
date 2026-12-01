#!/usr/bin/env python3
"""Two-layer checker for s0158 logistics record entries."""
from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["record_id", "shipment_ref", "event_date", "status", "quantity", "notes"]
STATUSES = {"received", "stored", "dispatched", "delivered"}


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc.__class__.__name__})."


def _valid_date(s: Any) -> bool:
    if not isinstance(s, str) or len(s) != 10:
        return False
    try:
        datetime.date.fromisoformat(s)
        return True
    except ValueError:
        return False


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Keys must be exactly record_id, shipment_ref, event_date, status, quantity, notes in that order.")
    if not _valid_date(obj.get("event_date")):
        fixes.append("FIX: event_date must be a real date in YYYY-MM-DD form.")
    if obj.get("status") not in STATUSES:
        fixes.append("FIX: status must be one of received, stored, dispatched, delivered.")
    q = obj.get("quantity")
    if not isinstance(q, int) or isinstance(q, bool) or q < 0:
        fixes.append("FIX: quantity must be a non-negative integer, not a string.")
    for k in ("record_id", "shipment_ref", "notes"):
        if not isinstance(obj.get(k), str):
            fixes.append(f"FIX: {k} must be a string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} has wrong type.")
        elif k == "quantity":
            if ev != ov:
                errors.append("FAIL: quantity differs.")
        elif ev != ov:
            errors.append(f"FAIL: {k} differs from expected.")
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
