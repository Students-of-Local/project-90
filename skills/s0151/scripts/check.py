#!/usr/bin/env python3
"""Two-layer checker for s0151: revenue, sales count, expenses, net."""
from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

KEYS = ["revenue", "sales_count", "expenses", "net"]


def parse_records(text: str) -> list[tuple[str, Decimal]]:
    recs = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        kind = parts[0].lower()
        try:
            amt = Decimal(parts[1])
        except InvalidOperation:
            continue
        recs.append((kind, amt))
    return recs


def expected_from_input(case_input: str) -> dict[str, Any]:
    recs = parse_records(case_input)
    rev = sum((a for k, a in recs if k == "sale"), Decimal(0))
    rev -= sum((a for k, a in recs if k == "refund"), Decimal(0))
    cnt = sum(1 for k, _ in recs if k == "sale")
    exp = sum((a for k, a in recs if k == "expense"), Decimal(0))
    return {"revenue": rev, "sales_count": cnt, "expenses": exp, "net": rev - exp}


def _parse_output(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single JSON object with no extra text."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse_output(output)
    if errs:
        return errs
    fixes: list[str] = []
    if set(obj.keys()) != set(KEYS):
        fixes.append(f"FIX: Use exactly the keys {KEYS}.")
    for k in ("revenue", "expenses", "net"):
        v = obj.get(k)
        if type(v) not in (int, float):
            fixes.append(f"FIX: '{k}' must be a JSON number.")
    if type(obj.get("sales_count")) is not int:
        fixes.append("FIX: 'sales_count' must be a JSON integer.")
    if not fixes and isinstance(case_input, str):
        exp = expected_from_input(case_input)
        if obj.get("sales_count") != exp["sales_count"]:
            fixes.append("FIX: Recount only type 'sale' records for sales_count.")
        if abs(float(obj["net"]) - float(obj["revenue"]) + float(obj["expenses"])) > 0.005:
            fixes.append("FIX: net must equal revenue minus expenses.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errs = check_runtime(case["input"], output)
    obj, perr = _parse_output(output)
    if perr or obj is None:
        return errs or perr
    exp = case["expected"]
    for k in KEYS:
        if k not in exp:
            continue
        ev, ov = exp[k], obj.get(k)
        if k == "sales_count":
            if type(ov) is not int or ov != int(ev):
                errs.append(f"FAIL: {k} expected {ev}, got {ov!r}")
        else:
            if type(ov) not in (int, float):
                errs.append(f"FAIL: {k} must be a number, got {ov!r}")
                continue
            try:
                d = abs(Decimal(str(ov)) - Decimal(str(ev)))
            except InvalidOperation:
                errs.append(f"FAIL: {k} not comparable")
                continue
            if d >= Decimal("0.005"):
                errs.append(f"FAIL: {k} expected {ev}, got {ov}")
    if set(obj.keys()) != set(KEYS):
        errs.append("FAIL: extra or missing keys")
    return errs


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
