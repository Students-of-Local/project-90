#!/usr/bin/env python3
"""Two-layer checker for s0144: order transaction and shipment e-mail confirmation."""
from __future__ import annotations

import argparse
import datetime
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = ["to", "order_number", "subject", "body", "total_charged", "currency",
        "carrier", "tracking_number", "estimated_delivery"]
STR_KEYS = ["to", "order_number", "subject", "body", "currency", "carrier",
            "tracking_number", "estimated_delivery"]
CURRENCIES = {"USD", "EUR", "GBP", "CAD"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output bare JSON."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys: " + ", ".join(KEYS) + ".")
        return fixes
    for k in STR_KEYS:
        if not isinstance(obj[k], str):
            fixes.append(f"FIX: `{k}` must be a string.")
    if not isinstance(obj["total_charged"], (int, float)) or isinstance(obj["total_charged"], bool):
        fixes.append("FIX: `total_charged` must be a plain number.")
    if isinstance(obj.get("currency"), str) and obj["currency"] not in CURRENCIES:
        fixes.append("FIX: `currency` must be one of USD, EUR, GBP, CAD.")
    ed = obj.get("estimated_delivery")
    if isinstance(ed, str):
        try:
            datetime.date.fromisoformat(ed)
        except ValueError:
            fixes.append("FIX: `estimated_delivery` must be a valid YYYY-MM-DD date.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if type(ev) is not type(ov) or ev != ov:
                errors.append(f"FAIL: `{k}` mismatch.")
        elif isinstance(ev, str):
            if not isinstance(ov, str) or ov != ev:
                errors.append(f"FAIL: `{k}` mismatch.")
        elif isinstance(ev, (int, float)):
            if not isinstance(ov, (int, float)) or isinstance(ov, bool):
                errors.append(f"FAIL: `{k}` must be a number.")
            elif not math.isclose(float(ov), float(ev), rel_tol=0, abs_tol=1e-9):
                errors.append(f"FAIL: `{k}` mismatch.")
        else:
            if ov != ev:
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
