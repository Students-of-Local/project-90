#!/usr/bin/env python3
"""Two-layer checker for s0144."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["subject", "order_id", "customer_name", "ship_date", "carrier", "tracking_number", "total"]
TEXT_KEYS = ["subject", "order_id", "customer_name", "carrier", "tracking_number"]


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as exc:
        return None, f"FIX: Output must be a single valid JSON object ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys subject, order_id, customer_name, ship_date, carrier, tracking_number, total.")
    for k in TEXT_KEYS:
        if k in obj and not isinstance(obj[k], str):
            fixes.append(f"FIX: {k} must be a string.")
    if "total" in obj and (isinstance(obj["total"], bool) or not isinstance(obj["total"], (int, float))):
        fixes.append("FIX: total must be a number.")
    if "ship_date" in obj and isinstance(obj["ship_date"], str):
        import re
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", obj["ship_date"]):
            fixes.append("FIX: ship_date must be YYYY-MM-DD.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        ev = exp[k]
        gv = obj[k]
        if isinstance(ev, bool) or isinstance(gv, bool):
            if type(ev) is not type(gv) or ev != gv:
                errors.append(f"FAIL: {k} mismatch.")
        elif isinstance(ev, (int, float)):
            if not isinstance(gv, (int, float)) or abs(float(gv) - float(ev)) >= 1e-9:
                errors.append(f"FAIL: {k} mismatch.")
        else:
            if type(gv) is not type(ev) or gv != ev:
                errors.append(f"FAIL: {k} mismatch.")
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
