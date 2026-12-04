#!/usr/bin/env python3
"""Two-layer checker for s0071 (wind farm operations cost estimate)."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

CATS = ["preventive", "repair", "operations"]
KEYS = ["site_name", "orders", "preventive_total", "repair_total", "operations_total", "grand_total"]
ORDER_KEYS = ["order_id", "category", "cost"]
TOL = 0.005


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _parse(output: str):
    text = (output or "").strip()
    if not text:
        return None, ["FIX: Output is empty. Print the JSON object."]
    m = re.match(r"^```[a-zA-Z]*\s*\n(.*)\n```$", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        data = json.loads(text)
    except Exception:
        return None, ["FIX: Output is not valid JSON. Print only one JSON object with no extra words."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be a JSON object."]
    return data, []


def _structure(data: dict) -> list[str]:
    fixes: list[str] = []
    for k in KEYS:
        if k not in data:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in data:
        if k not in KEYS:
            fixes.append(f"FIX: Remove unknown key '{k}'.")
    if fixes:
        return fixes
    if not isinstance(data["site_name"], str):
        fixes.append("FIX: site_name must be a string.")
    for k in KEYS[2:]:
        if not _isnum(data[k]):
            fixes.append(f"FIX: {k} must be a plain number (no quotes, no $, no commas).")
        elif data[k] < 0:
            fixes.append(f"FIX: {k} must not be negative.")
    if not isinstance(data["orders"], list):
        fixes.append("FIX: orders must be a list.")
        return fixes
    for i, o in enumerate(data["orders"]):
        if not isinstance(o, dict):
            fixes.append(f"FIX: orders[{i}] must be an object.")
            continue
        for k in ORDER_KEYS:
            if k not in o:
                fixes.append(f"FIX: orders[{i}] is missing '{k}'.")
        for k in o:
            if k not in ORDER_KEYS:
                fixes.append(f"FIX: orders[{i}] remove unknown key '{k}'.")
        if "order_id" in o and not isinstance(o["order_id"], str):
            fixes.append(f"FIX: orders[{i}].order_id must be a string.")
        if "category" in o and o["category"] not in CATS:
            fixes.append(f"FIX: orders[{i}].category must be one of preventive, repair, operations.")
        if "cost" in o:
            if not _isnum(o["cost"]):
                fixes.append(f"FIX: orders[{i}].cost must be a plain number.")
            elif o["cost"] < 0:
                fixes.append(f"FIX: orders[{i}].cost must not be negative.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, fixes = _parse(output)
    if fixes:
        return fixes
    fixes = _structure(data)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if data["site_name"] not in text:
        fixes.append("FIX: site_name must be copied exactly from the packet header.")
    if not data["orders"]:
        fixes.append("FIX: orders is empty. List every work order from the packet.")
    sums = {c: 0.0 for c in CATS}
    for i, o in enumerate(data["orders"]):
        if o["order_id"] not in text:
            fixes.append(f"FIX: orders[{i}].order_id '{o['order_id']}' is not in the packet. Copy ids exactly.")
        sums[o["category"]] += o["cost"]
    seen = [o["order_id"] for o in data["orders"]]
    if len(set(seen)) != len(seen):
        fixes.append("FIX: An order id appears twice. List each work order once.")
    for c in CATS:
        key = c + "_total"
        if abs(sums[c] - data[key]) > 0.011:
            fixes.append(f"FIX: {key} is {data[key]} but the {c} order costs add up to {round(sums[c], 2)}.")
    grand = sum(data[c + "_total"] for c in CATS)
    if abs(grand - data["grand_total"]) > 0.011:
        fixes.append(f"FIX: grand_total is {data['grand_total']} but the three totals add up to {round(grand, 2)}.")
    return fixes


def _expected(case: dict) -> dict | None:
    exp = case.get("expected")
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            return None
    return exp if isinstance(exp, dict) else None


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    data, perr = _parse(output)
    if perr:
        return errors
    if _structure(data):
        return errors
    exp = _expected(case)
    if exp is None:
        errors.append("FAIL: case has no usable expected answer.")
        return errors
    if data["site_name"] != exp.get("site_name"):
        errors.append("FAIL: site_name differs from expected.")
    eo = exp.get("orders", [])
    if len(data["orders"]) != len(eo):
        errors.append(f"FAIL: expected {len(eo)} orders, got {len(data['orders'])}.")
    else:
        for i, (g, e) in enumerate(zip(data["orders"], eo)):
            if g["order_id"] != e["order_id"]:
                errors.append(f"FAIL: orders[{i}].order_id differs from expected.")
            if g["category"] != e["category"]:
                errors.append(f"FAIL: orders[{i}].category differs from expected.")
            if abs(g["cost"] - e["cost"]) > TOL:
                errors.append(f"FAIL: orders[{i}].cost differs from expected.")
    for k in KEYS[2:]:
        if abs(data[k] - exp[k]) > TOL:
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
