#!/usr/bin/env python3
"""Two-layer checker for s0151 (online store revenue, sales, expenses).

Layer 1 (runtime): sees only the input and the output; checks shape and internal arithmetic.
Layer 2 (grade): runtime + exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

STATUS = ("completed", "cancelled", "refunded")
CATS = ("product_cost", "shipping", "platform_fees", "advertising", "other")
TOP = ("store", "orders", "sales", "refunds", "revenue", "expenses", "total_expenses", "net_profit")
NUM_TOP = ("sales", "refunds", "revenue", "total_expenses", "net_profit")
TOL = 0.015


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _parse(output: str):
    s = output.strip()
    if not s:
        return None, "FIX: Output is empty. Reply with one JSON object."
    if s.startswith("```") and s.endswith("```") and len(s) > 6:
        s = s[3:-3].strip()
        if s.lower().startswith("json"):
            s = s[4:].strip()
    try:
        return json.loads(s), None
    except Exception:
        return None, "FIX: Output is not a single valid JSON object. Reply with only the JSON, no extra text."


def _two_dp(v: float) -> bool:
    return abs(v * 100 - round(v * 100)) < 1e-6


def _runtime_obj(case_input: Any, obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object."]
    missing = [k for k in TOP if k not in obj]
    extra = [k for k in obj if k not in TOP]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing))
    if extra:
        fixes.append("FIX: Remove unknown keys: " + ", ".join(map(str, extra)))
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    if not isinstance(obj["store"], str) or not obj["store"]:
        fixes.append("FIX: store must be the store name as text.")
    elif obj["store"] not in text:
        fixes.append("FIX: store must be copied exactly from the input.")
    for k in NUM_TOP:
        if not _isnum(obj[k]):
            fixes.append(f"FIX: {k} must be a plain number (no quotes, no $, no commas).")
        elif not _two_dp(float(obj[k])):
            fixes.append(f"FIX: {k} must have at most 2 decimals.")
    exp = obj["expenses"]
    if not isinstance(exp, dict) or set(exp) != set(CATS):
        fixes.append("FIX: expenses must be an object with exactly: " + ", ".join(CATS))
    else:
        for c in CATS:
            if not _isnum(exp[c]):
                fixes.append(f"FIX: expenses.{c} must be a plain number.")
            elif not _two_dp(float(exp[c])):
                fixes.append(f"FIX: expenses.{c} must have at most 2 decimals.")
    orders = obj["orders"]
    if not isinstance(orders, list):
        fixes.append("FIX: orders must be a list.")
        return fixes
    sales = refunds = 0.0
    ok_orders = True
    for i, o in enumerate(orders):
        if (not isinstance(o, dict) or set(o) != {"order_id", "status", "line_total"}
                or not isinstance(o.get("order_id"), str) or o.get("status") not in STATUS
                or not _isnum(o.get("line_total"))):
            fixes.append(f"FIX: orders[{i}] must be {{order_id (text), status (completed|cancelled|refunded), line_total (number)}}.")
            ok_orders = False
            continue
        if o["order_id"] not in text:
            fixes.append(f"FIX: orders[{i}].order_id is not in the input; copy it exactly.")
        if not _two_dp(float(o["line_total"])):
            fixes.append(f"FIX: orders[{i}].line_total must have at most 2 decimals.")
        if o["status"] != "cancelled":
            sales += o["line_total"]
        if o["status"] == "refunded":
            refunds += o["line_total"]
    if fixes:
        return fixes
    if ok_orders:
        if abs(obj["sales"] - sales) > TOL:
            fixes.append(f"FIX: sales must equal the sum of line_total of completed and refunded orders ({sales:.2f}).")
        if abs(obj["refunds"] - refunds) > TOL:
            fixes.append(f"FIX: refunds must equal the sum of line_total of refunded orders ({refunds:.2f}).")
    if abs(obj["revenue"] - (obj["sales"] - obj["refunds"])) > TOL:
        fixes.append("FIX: revenue must equal sales minus refunds.")
    tot = sum(float(exp[c]) for c in CATS)
    if abs(obj["total_expenses"] - tot) > TOL:
        fixes.append(f"FIX: total_expenses must equal the sum of the five expense categories ({tot:.2f}).")
    if abs(obj["net_profit"] - (obj["revenue"] - obj["total_expenses"])) > TOL:
        fixes.append("FIX: net_profit must equal revenue minus total_expenses.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    return _runtime_obj(case_input, obj)


def _cmp(exp: Any, act: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(act, bool) or act != exp:
            out.append(f"FAIL: {path} differs from the expected value.")
    elif isinstance(exp, (int, float)):
        if not _isnum(act) or abs(act - exp) >= 0.005:
            out.append(f"FAIL: {path} is wrong (expected {exp}).")
    elif isinstance(exp, str):
        if not isinstance(act, str) or act != exp:
            out.append(f"FAIL: {path} is wrong (expected {exp!r}).")
    elif isinstance(exp, dict):
        if not isinstance(act, dict) or set(act) != set(exp):
            out.append(f"FAIL: {path} has the wrong keys.")
            return
        for k in exp:
            _cmp(exp[k], act[k], f"{path}.{k}", out)
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(act) != len(exp):
            out.append(f"FAIL: {path} has the wrong length.")
            return
        for i, (e, a) in enumerate(zip(exp, act)):
            _cmp(e, a, f"{path}[{i}]", out)
    elif act != exp:
        out.append(f"FAIL: {path} differs from the expected value.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    errors = _runtime_obj(case["input"], obj)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    if expected is None:
        errors.append("FAIL: case has no expected answer.")
        return errors
    _cmp(expected, obj, "$", errors)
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
