#!/usr/bin/env python3
"""Two-layer checker for s1147."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DISPOSITIONS = {"approved", "declined", "referred"}
TYPES = {"check_cash", "card_advance"}
REASONS = {"within_limit", "over_single_limit", "over_daily_limit", "failed_id_check", "chargeback_flag"}
FIELDS = ["patron", "transaction_type", "disposition", "amount_usd", "fee_usd", "net_cash_usd", "reason"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output one JSON object."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != set(FIELDS):
        fixes.append("FIX: Output must have exactly the keys: " + ", ".join(FIELDS) + ".")
        return fixes
    if not isinstance(obj["patron"], str):
        fixes.append("FIX: patron must be a string.")
    if obj["transaction_type"] not in TYPES:
        fixes.append("FIX: transaction_type must be check_cash or card_advance.")
    if obj["disposition"] not in DISPOSITIONS:
        fixes.append("FIX: disposition must be approved, declined, or referred.")
    if obj["reason"] not in REASONS:
        fixes.append("FIX: reason must be one of the listed reason values.")
    for k in ("amount_usd", "fee_usd", "net_cash_usd"):
        if not _is_num(obj[k]):
            fixes.append(f"FIX: {k} must be a plain number.")
    if obj["disposition"] != "approved" and _is_num(obj["net_cash_usd"]) and obj["net_cash_usd"] != 0:
        fixes.append("FIX: net_cash_usd must be 0 unless approved.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in FIELDS:
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if ev is not ov:
                errors.append(f"FAIL: {k} mismatch.")
        elif isinstance(ev, (int, float)):
            if not _is_num(ov):
                errors.append(f"FAIL: {k} must be a number.")
            elif abs(float(ev) - float(ov)) > 1e-6:
                errors.append(f"FAIL: {k} expected {ev}, got {ov}.")
        else:
            if type(ev) is not type(ov) or ev != ov:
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
