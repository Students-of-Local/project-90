#!/usr/bin/env python3
"""Deterministic two-layer checker for s0913 (cash receipts balancing)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["outlet", "business_date", "cash_receipts", "card_receipts", "other_receipts",
        "total_receipts", "expected_cash", "variance", "status"]
MONEY_KEYS = ["cash_receipts", "card_receipts", "other_receipts", "total_receipts",
              "expected_cash", "variance"]
STATUSES = {"balanced", "over", "short"}


def _parse(output: str) -> dict[str, Any] | None:
    s = output.strip()
    try:
        obj = json.loads(s)
    except (json.JSONDecodeError, ValueError):
        return None
    return obj if isinstance(obj, dict) else None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output must be a single JSON object with no fences or extra text."]
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Use exactly these keys in order: " + ", ".join(KEYS) + ".")
    for k in MONEY_KEYS:
        v = obj.get(k)
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            fixes.append(f"FIX: `{k}` must be a number.")
    if obj.get("status") not in STATUSES:
        fixes.append("FIX: `status` must be balanced, over, or short.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        ev = exp[k]
        gv = obj[k]
        if isinstance(ev, str):
            if type(gv) is not str or gv != ev:
                errors.append(f"FAIL: `{k}` expected {ev!r}, got {gv!r}.")
        elif isinstance(ev, bool):
            if type(gv) is not bool or gv != ev:
                errors.append(f"FAIL: `{k}` expected {ev!r}, got {gv!r}.")
        else:
            if isinstance(gv, bool) or not isinstance(gv, (int, float)):
                errors.append(f"FAIL: `{k}` must be a number.")
            elif abs(float(gv) - float(ev)) > 0.004:
                errors.append(f"FAIL: `{k}` expected {ev}, got {gv}.")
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
