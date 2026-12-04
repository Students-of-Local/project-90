#!/usr/bin/env python3
"""Two-layer checker for s0144: order shipment confirmation.

Layer 1 (check_runtime): sees only the input and the candidate output.
Layer 2 (check_grade): adds hidden checks against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ["subject", "greeting", "order_number", "payment_status", "order_total",
        "carrier", "tracking_number", "ship_date", "items"]
STATUSES = {"paid", "pending", "refunded"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str):
    try:
        return json.loads(output), None
    except (json.JSONDecodeError, TypeError) as exc:
        return None, f"FIX: Output is not valid JSON ({exc}). Return one JSON object only, no fences."


def _shape_fixes(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append(f"FIX: Missing keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected keys: {', '.join(extra)}.")
    if obj.get("subject") != "Your order has shipped":
        fixes.append("FIX: subject must be exactly 'Your order has shipped'.")
    if obj.get("payment_status") not in STATUSES:
        fixes.append("FIX: payment_status must be paid, pending or refunded.")
    total = obj.get("order_total")
    if isinstance(total, bool) or not isinstance(total, (int, float)):
        fixes.append("FIX: order_total must be a plain number with no currency or commas.")
    ship = obj.get("ship_date")
    if not isinstance(ship, str) or not DATE_RE.match(ship):
        fixes.append("FIX: ship_date must be YYYY-MM-DD.")
    items = obj.get("items")
    if not isinstance(items, list):
        fixes.append("FIX: items must be an array.")
    else:
        for i, it in enumerate(items):
            if not isinstance(it, dict) or not isinstance(it.get("name"), str):
                fixes.append(f"FIX: items[{i}] needs a string name.")
            q = it.get("quantity") if isinstance(it, dict) else None
            if isinstance(q, bool) or not isinstance(q, int):
                fixes.append(f"FIX: items[{i}].quantity must be a whole integer.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    return _shape_fixes(obj)


def _same_value(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) < 1e-6
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same_value(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(_same_value(a[k], b[k]) for k in a)
    return type(a) is type(b) and a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    expected = case["expected"]
    for key in KEYS:
        if not _same_value(obj.get(key), expected.get(key)):
            errors.append(f"FAIL: {key} is {obj.get(key)!r}, expected {expected.get(key)!r}.")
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
