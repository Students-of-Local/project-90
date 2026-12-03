#!/usr/bin/env python3
"""Two-layer checker for s0918 (bar order / requisition list)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = {"bar", "lines", "total_order_cost", "total_cases"}
LINE_KEYS = {"name", "vendor", "action", "requisition_units", "order_cases", "order_cost"}
ACTIONS = {"none", "requisition", "order", "requisition_and_order"}
TOL = 0.001


def _isint(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v.is_integer()


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _parse(output: str):
    text = output.strip() if isinstance(output, str) else ""
    if not text:
        return None, ["FIX: Output is empty. Reply with one JSON object."]
    try:
        return json.loads(text), []
    except Exception:
        return None, ["FIX: Output is not valid JSON. Reply with only one JSON object, no ``` fences, no extra words."]


def _shape(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    if set(obj) != TOP_KEYS:
        fixes.append("FIX: Top-level keys must be exactly bar, lines, total_order_cost, total_cases.")
        return fixes
    if not isinstance(obj["bar"], str):
        fixes.append("FIX: bar must be a string.")
    if not _isnum(obj["total_order_cost"]):
        fixes.append("FIX: total_order_cost must be a number.")
    if not _isint(obj["total_cases"]):
        fixes.append("FIX: total_cases must be a whole number.")
    if not isinstance(obj["lines"], list):
        fixes.append("FIX: lines must be an array.")
        return fixes
    for i, ln in enumerate(obj["lines"]):
        tag = f"lines[{i}]"
        if not isinstance(ln, dict) or set(ln) != LINE_KEYS:
            fixes.append(f"FIX: {tag} must have exactly the keys name, vendor, action, requisition_units, order_cases, order_cost.")
            continue
        if not isinstance(ln["name"], str) or not isinstance(ln["vendor"], str):
            fixes.append(f"FIX: {tag} name and vendor must be strings.")
        if ln["action"] not in ACTIONS:
            fixes.append(f"FIX: {tag} action must be none, requisition, order or requisition_and_order.")
        if not _isint(ln["requisition_units"]) or ln["requisition_units"] < 0:
            fixes.append(f"FIX: {tag} requisition_units must be a whole number >= 0.")
        if not _isint(ln["order_cases"]) or ln["order_cases"] < 0:
            fixes.append(f"FIX: {tag} order_cases must be a whole number >= 0.")
        if not _isnum(ln["order_cost"]) or ln["order_cost"] < 0:
            fixes.append(f"FIX: {tag} order_cost must be a number >= 0 with no $ sign.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    fixes = _shape(obj)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if obj["bar"] not in text:
        fixes.append("FIX: bar must be the bar name copied exactly from the sheet.")
    sum_cost = 0.0
    sum_cases = 0
    for i, ln in enumerate(obj["lines"]):
        tag = f"lines[{i}]"
        if ln["name"] not in text:
            fixes.append(f"FIX: {tag} name is not found in the sheet; copy it exactly.")
        if ln["vendor"] not in text:
            fixes.append(f"FIX: {tag} vendor is not found in the sheet; copy it exactly.")
        req = int(ln["requisition_units"])
        cases = int(ln["order_cases"])
        if req > 0 and cases > 0:
            want = "requisition_and_order"
        elif req > 0:
            want = "requisition"
        elif cases > 0:
            want = "order"
        else:
            want = "none"
        if ln["action"] != want:
            fixes.append(f"FIX: {tag} action should be {want} for requisition_units={req} and order_cases={cases}.")
        if cases == 0 and abs(float(ln["order_cost"])) > TOL:
            fixes.append(f"FIX: {tag} order_cost must be 0 when order_cases is 0.")
        if cases > 0 and float(ln["order_cost"]) <= 0:
            fixes.append(f"FIX: {tag} order_cost must be above 0 when order_cases is above 0.")
        sum_cost += float(ln["order_cost"])
        sum_cases += cases
    if abs(sum_cost - float(obj["total_order_cost"])) > 0.005:
        fixes.append(f"FIX: total_order_cost must equal the sum of the order_cost values ({sum_cost:.2f}).")
    if sum_cases != int(obj["total_cases"]):
        fixes.append(f"FIX: total_cases must equal the sum of order_cases ({sum_cases}).")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case.get("expected")
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            exp = None
    if not isinstance(exp, dict):
        return ["FAIL: case has no expected answer."]
    if obj["bar"] != exp["bar"]:
        errors.append("FAIL: bar differs from expected.")
    if abs(float(obj["total_order_cost"]) - float(exp["total_order_cost"])) > TOL:
        errors.append("FAIL: total_order_cost differs from expected.")
    if int(obj["total_cases"]) != int(exp["total_cases"]):
        errors.append("FAIL: total_cases differs from expected.")
    if len(obj["lines"]) != len(exp["lines"]):
        errors.append("FAIL: number of lines differs from expected.")
        return errors
    for i, (g, e) in enumerate(zip(obj["lines"], exp["lines"])):
        tag = f"lines[{i}]"
        for k in ("name", "vendor", "action"):
            if g[k] != e[k]:
                errors.append(f"FAIL: {tag}.{k} differs from expected.")
        for k in ("requisition_units", "order_cases"):
            if int(g[k]) != int(e[k]):
                errors.append(f"FAIL: {tag}.{k} differs from expected.")
        if abs(float(g["order_cost"]) - float(e["order_cost"])) > TOL:
            errors.append(f"FAIL: {tag}.order_cost differs from expected.")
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
