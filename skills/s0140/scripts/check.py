#!/usr/bin/env python3
"""Two-layer checker for s0140 (farm order review).

Layer 1 (runtime): sees only the input and the answer; self-consistency FIX lines.
Layer 2 (grade): runtime plus exact comparison to case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

PRODUCTS = ["corn", "soybeans", "wheat", "oats", "barley", "sorghum"]
ORDER_KEYS = {"order_no", "product", "quantity", "counted"}
PRODUCT_KEYS = {"product", "demand", "on_hand", "inbound", "to_buy", "action"}


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _parse(output: str):
    s = output.strip()
    if not s:
        return None, "FIX: Output is empty."
    if s.startswith("```"):
        return None, "FIX: Remove the ``` fences; reply with the JSON object only."
    try:
        return json.loads(s), None
    except Exception:
        return None, "FIX: Output is not a single valid JSON object; remove any extra words and fix the syntax."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: The reply must be a JSON object with keys orders and products."]
    if set(data.keys()) != {"orders", "products"}:
        return ["FIX: The object must have exactly the keys orders and products."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    orders = data["orders"]
    products = data["products"]
    if not isinstance(orders, list) or not orders:
        fixes.append("FIX: orders must be a non-empty list with one entry per order line.")
        orders = []
    if not isinstance(products, list) or not products:
        fixes.append("FIX: products must be a non-empty list with one entry per stock sheet row.")
        products = []
    counted_sum: dict[str, int] = {}
    for i, o in enumerate(orders):
        tag = f"orders[{i}]"
        if not isinstance(o, dict) or set(o.keys()) != ORDER_KEYS:
            fixes.append(f"FIX: {tag} must have exactly the keys order_no, product, quantity, counted.")
            continue
        if not isinstance(o["order_no"], str) or o["order_no"] not in text:
            fixes.append(f"FIX: {tag} order_no must be copied exactly from the order log.")
        if o["product"] not in PRODUCTS:
            fixes.append(f"FIX: {tag} product must be one of {', '.join(PRODUCTS)} (lowercase).")
        if not _is_int(o["quantity"]) or o["quantity"] < 0:
            fixes.append(f"FIX: {tag} quantity must be a whole number without quotes or commas.")
        if o["counted"] not in ("yes", "no"):
            fixes.append(f"FIX: {tag} counted must be yes or no.")
        elif o["counted"] == "yes" and _is_int(o["quantity"]) and isinstance(o["product"], str):
            counted_sum[o["product"]] = counted_sum.get(o["product"], 0) + int(o["quantity"])
    seen = set()
    for i, p in enumerate(products):
        tag = f"products[{i}]"
        if not isinstance(p, dict) or set(p.keys()) != PRODUCT_KEYS:
            fixes.append(f"FIX: {tag} must have exactly the keys product, demand, on_hand, inbound, to_buy, action.")
            continue
        if p["product"] not in PRODUCTS:
            fixes.append(f"FIX: {tag} product must be one of {', '.join(PRODUCTS)} (lowercase).")
            continue
        if p["product"] in seen:
            fixes.append(f"FIX: {tag} product {p['product']} appears twice; list each stock row once.")
        seen.add(p["product"])
        nums_ok = True
        for k in ("demand", "on_hand", "inbound", "to_buy"):
            if not _is_int(p[k]) or p[k] < 0:
                fixes.append(f"FIX: {tag} {k} must be a whole number of 0 or more, without quotes.")
                nums_ok = False
        if p["action"] not in ("buy", "no_purchase"):
            fixes.append(f"FIX: {tag} action must be buy or no_purchase.")
        if not nums_ok:
            continue
        want_demand = counted_sum.get(p["product"], 0)
        if int(p["demand"]) != want_demand:
            fixes.append(f"FIX: {tag} demand must be the sum of counted yes quantities for {p['product']} ({want_demand}).")
        want_buy = max(0, int(p["demand"]) - int(p["on_hand"]) - int(p["inbound"]))
        if int(p["to_buy"]) != want_buy:
            fixes.append(f"FIX: {tag} to_buy must be demand - on_hand - inbound, minimum 0 ({want_buy}).")
        want_action = "buy" if int(p["to_buy"]) > 0 else "no_purchase"
        if p["action"] != want_action:
            fixes.append(f"FIX: {tag} action must be {want_action} when to_buy is {p['to_buy']}.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not (isinstance(got, bool) and got == exp):
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, int):
        if not (_is_int(got) and int(got) == exp):
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, str):
        if not (isinstance(got, str) and got == exp):
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} expected a list of length {len(exp)}.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, f"{path}[{i}]", errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append(f"FAIL: {path} expected keys {sorted(exp.keys())}.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", errs)
    elif exp != got:
        errs.append(f"FAIL: {path} expected {exp!r}.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    data, err = _parse(output)
    if err:
        return errors or [err]
    _cmp(expected, data, "answer", errors)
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
